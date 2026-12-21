"""Local SR JobPilot autofill agent with per-application submit confirmation.

The agent fills conservative profile fields, uploads the selected resume, then
waits for the user to review the visible form. It clicks one clearly labelled
final submit control only after the user types the exact application-specific
confirmation phrase. CAPTCHA, OTP, passwords, consent and legal declarations
are never completed or bypassed.
"""
import base64
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from field_mapping import field_value
from submission_policy import is_safe_submit_label


def safe_target(package):
    application = package["application"]
    url = application["application_url"]
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if (
        parsed.scheme != "https"
        or host != application["allowed_hostname"]
        or parsed.port not in (None, 443)
        or parsed.username
        or parsed.password
    ):
        raise ValueError("Application URL host does not match the approved autofill package.")
    allowed = {
        "Greenhouse": ("boards.greenhouse.io", "job-boards.greenhouse.io"),
        "Lever": ("jobs.lever.co",),
        "Ashby": ("jobs.ashbyhq.com",),
    }
    platform = application["ats_platform"]
    if platform not in allowed or not any(
        host == root or host.endswith("." + root) for root in allowed[platform]
    ):
        raise ValueError("Unsupported ATS host. Refusing to open this URL.")
    return url


def host_is_allowed(page, platform):
    parsed = urlparse(page.url)
    host = (parsed.hostname or "").lower().rstrip(".")
    roots = {
        "Greenhouse": ("boards.greenhouse.io", "job-boards.greenhouse.io"),
        "Lever": ("jobs.lever.co",),
        "Ashby": ("jobs.ashbyhq.com",),
    }.get(platform, ())
    return (
        parsed.scheme == "https"
        and parsed.port in (None, 443)
        and any(host == root or host.endswith("." + root) for root in roots)
    )


def visible_challenge_or_sensitive_gate(page):
    """Do not automate submission when a CAPTCHA/OTP/password gate is present."""
    selectors = [
        'iframe[src*="captcha" i]',
        'iframe[title*="captcha" i]',
        '[class*="captcha" i]',
        '[id*="captcha" i]',
        'input[autocomplete="one-time-code"]',
        'input[name*="otp" i]',
        'input[id*="otp" i]',
        'input[type="password"]',
    ]
    for selector in selectors:
        try:
            locator = page.locator(selector)
            for index in range(locator.count()):
                if locator.nth(index).is_visible():
                    return True
        except Exception:
            continue
    return False


def submit_candidates(page):
    """Return visible, enabled buttons with an unambiguous final-submit label."""
    candidates = []
    controls = page.locator('button, input[type="submit"], [role="button"]')
    for index in range(controls.count()):
        control = controls.nth(index)
        try:
            if not control.is_visible() or not control.is_enabled():
                continue
            metadata = control.evaluate(
                """el => ({
                  label: (el.innerText || el.value || el.getAttribute('aria-label') || '').trim(),
                  type: el.type || '',
                  insideForm: Boolean(el.closest('form'))
                })"""
            )
            control_type = metadata["type"] if metadata["insideForm"] else ""
            label = metadata["label"]
            if is_safe_submit_label(label, control_type):
                candidates.append((control, label))
        except Exception:
            continue
    return candidates


def run(package_path: Path):
    package = json.loads(package_path.read_text(encoding="utf-8"))
    target = safe_target(package)
    application = package["application"]
    resume = package["resume"]
    resume_suffix = Path(resume["filename"]).suffix.lower()
    if resume_suffix not in {".pdf", ".docx"} or resume["mime_type"] not in {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }:
        raise ValueError("The package does not contain a supported PDF or DOCX resume.")
    resume_bytes = base64.b64decode(resume["base64"], validate=True)
    if not resume_bytes or len(resume_bytes) > 5 * 1024 * 1024:
        raise ValueError("The resume is empty or exceeds the 5 MB limit.")

    resume_path = package_path.with_name(
        f"sr-jobpilot-resume-{application['id']}{resume_suffix}"
    )
    resume_path.write_bytes(resume_bytes)
    candidate = package["candidate"]
    filled = []
    skipped = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        try:
            page.goto(target, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1500)
            if not host_is_allowed(page, application["ats_platform"]):
                raise ValueError(
                    "The employer page redirected outside the supported ATS host. "
                    "No candidate data was filled."
                )

            file_inputs = page.locator('input[type="file"]')
            for index in range(file_inputs.count()):
                locator = file_inputs.nth(index)
                try:
                    context = locator.evaluate(
                        """el => {
                          const label = el.labels ? Array.from(el.labels).map(x => x.innerText).join(' ') : '';
                          const parent = el.closest('label, [class*="field"], [class*="upload"]');
                          return (label + ' ' + (parent ? parent.innerText : '') + ' ' +
                            (el.getAttribute('aria-label') || '')).toLowerCase();
                        }"""
                    )
                    if re.search(r"resume|cv|curriculum", context):
                        locator.set_input_files(str(resume_path))
                        filled.append("resume file")
                        break
                except Exception:
                    skipped.append("resume upload control (needs manual review)")

            controls = page.locator(
                "input:not([type=hidden]):not([type=submit]):not([type=button]):"
                ":not([type=checkbox]):not([type=radio]):not([type=password]), textarea"
            )
            for index in range(controls.count()):
                locator = controls.nth(index)
                try:
                    if not locator.is_visible() or not locator.is_enabled():
                        continue
                    metadata = locator.evaluate(
                        """el => {
                          const labels = el.labels ? Array.from(el.labels).map(x => x.innerText).join(' ') : '';
                          const labelledBy = (el.getAttribute('aria-labelledby') || '').split(/\\s+/)
                            .map(id => document.getElementById(id)?.innerText || '').join(' ');
                          return {name:el.name,id:el.id,placeholder:el.placeholder,
                            aria:el.getAttribute('aria-label'),label:labels + ' ' + labelledBy,type:el.type};
                        }"""
                    )
                    value = field_value(metadata, candidate)
                    if value and not locator.input_value().strip():
                        locator.fill(value)
                        filled.append(
                            metadata.get("label") or metadata.get("name")
                            or metadata.get("id") or "matched field"
                        )
                except Exception:
                    skipped.append("one or more text fields could not be safely filled")

            selects = page.locator("select")
            for index in range(selects.count()):
                locator = selects.nth(index)
                try:
                    if not locator.is_visible() or not locator.is_enabled():
                        continue
                    metadata = locator.evaluate(
                        """el => {
                          const labels = el.labels ? Array.from(el.labels).map(x => x.innerText).join(' ') : '';
                          const labelledBy = (el.getAttribute('aria-labelledby') || '').split(/\\s+/)
                            .map(id => document.getElementById(id)?.innerText || '').join(' ');
                          return {name:el.name,id:el.id,aria:el.getAttribute('aria-label'),label:labels + ' ' + labelledBy};
                        }"""
                    )
                    value = field_value(metadata, candidate)
                    if not value:
                        continue
                    current = locator.locator("option:checked").first
                    if current.count() and current.inner_text().strip():
                        continue
                    options = locator.locator("option")
                    target_value = None
                    normalized_value = re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
                    for option_index in range(options.count()):
                        option = options.nth(option_index)
                        label = option.inner_text().strip()
                        normalized_label = re.sub(r"[^a-z0-9]+", " ", label.lower()).strip()
                        if normalized_label == normalized_value:
                            target_value = option.get_attribute("value")
                            break
                    if target_value:
                        locator.select_option(value=target_value)
                        filled.append(
                            metadata.get("label") or metadata.get("name")
                            or metadata.get("id") or "matched dropdown"
                        )
                except Exception:
                    skipped.append("one or more dropdowns need manual review")

            print("\nSR JobPilot autofill complete.")
            print("Company:", application.get("company", ""))
            print("Role:", application.get("job_title", ""))
            print("Fields filled:", len(filled))
            for item in filled:
                print(" -", item)
            print("Fields requiring manual review:", len(skipped))
            print("\nReview the entire form in the browser before continuing.")
            print("Do not proceed until you have personally checked every answer.")

            if visible_challenge_or_sensitive_gate(page):
                print(
                    "\nA CAPTCHA, OTP or password gate is present. "
                    "SR JobPilot will not automate submission on this page. "
                    "Complete any required step yourself and submit manually."
                )
                input("Press Enter after your manual review to close the browser...")
                return

            candidates = submit_candidates(page)
            if len(candidates) != 1:
                print(
                    "\nAutomatic submit is unavailable: expected exactly one clearly "
                    f"labelled final-submit control, found {len(candidates)}."
                )
                print("Please submit manually after reviewing the form.")
                input("Press Enter to close the browser...")
                return

            submit_control, submit_label = candidates[0]
            print("\nDetected final action:", submit_label)
            confirmation = input(
                f'Type "SUBMIT {application["id"]}" to send this application, '
                "or press Enter to skip: "
            ).strip()
            if confirmation != f"SUBMIT {application['id']}":
                print("Submission skipped. The form remains available for manual action.")
                input("Press Enter to close the browser...")
                return

            if not host_is_allowed(page, application["ats_platform"]):
                raise ValueError("The page changed to an unsupported host. Submission cancelled.")
            if visible_challenge_or_sensitive_gate(page):
                print("A CAPTCHA/OTP/password gate appeared. Submission cancelled.")
                input("Press Enter to close the browser...")
                return

            # This is the only submit click, guarded by a fresh, exact per-application
            # confirmation from the user after the visible form review.
            submit_control.click()
            try:
                page.wait_for_load_state("domcontentloaded", timeout=15000)
            except Exception:
                pass
            page.wait_for_timeout(2000)
            print("\nSubmit action was clicked after your explicit confirmation.")
            print("Check the employer page for its final confirmation/reference.")
            print("Do not mark this as submitted unless the employer confirms receipt.")
            input("Press Enter after recording the employer confirmation to close the browser...")
        finally:
            browser.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python apply.py path/to/autofill-package.json")
    run(Path(sys.argv[1]).resolve())
