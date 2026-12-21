"""Local SR JobPilot application form assistant.

Usage:
  python apply.py path/to/autofill-package.json

The agent opens a visible browser, fills conservative matching fields and uploads
the selected resume. It deliberately never clicks Submit/Apply, accepts legal
declarations, or interacts with CAPTCHA/OTP controls.
"""
import base64
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright


from field_mapping import field_value



def safe_target(package):
    application = package["application"]
    url = application["application_url"]
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme != "https" or host != application["allowed_hostname"] or parsed.port not in (None, 443) or parsed.username or parsed.password:
        raise ValueError("Application URL host does not match the approved autofill package.")
    allowed = {
        "Greenhouse": ("boards.greenhouse.io", "job-boards.greenhouse.io"),
        "Lever": ("jobs.lever.co",),
        "Ashby": ("jobs.ashbyhq.com",),
    }
    platform = application["ats_platform"]
    if platform not in allowed or not any(host == root or host.endswith("." + root) for root in allowed[platform]):
        raise ValueError("Unsupported ATS host. Refusing to open this URL.")
    return url


def field_value(metadata, candidate):
    text = " ".join(str(metadata.get(key) or "") for key in ("name", "id", "placeholder", "aria", "label"))
    normalized = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    if PROTECTED_WORDS.search(normalized):
        return None
    if re.search(r"first name|given name", normalized):
        return candidate.get("full_name", "").split(" ", 1)[0]
    if re.search(r"last name|family name|surname", normalized):
        parts = candidate.get("full_name", "").split()
        return " ".join(parts[1:]) if len(parts) > 1 else None
    mappings = [
        (r"email|e mail", "email"),
        (r"phone|mobile|telephone", "phone"),
        (r"full name|your name|name", "full_name"),
        (r"linkedin", "linkedin"),
        (r"portfolio|github|personal website|website", "portfolio"),

        (r"headline|professional title", "headline"),
        (r"summary|about|profile", "summary"),
        (r"education|school|university", "education"),
        (r"skill", "skills"),
        (r"experience|work history", "experience"),
        (r"project", "projects"),
        (r"certification", "certifications"),
        (r"language", "languages"),
    ]
    for pattern, key in mappings:
        if re.search(pattern, normalized) and candidate.get(key):
            return candidate[key]
    return None


def run(package_path: Path):
    package = json.loads(package_path.read_text(encoding="utf-8"))
    target = safe_target(package)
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
    resume_path = package_path.with_name(f"sr-jobpilot-resume-{package['application']['id']}{resume_suffix}")
    resume_path.write_bytes(resume_bytes)
    candidate = package["candidate"]
    filled = []
    skipped = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(target, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(1500)
        final_host = (urlparse(page.url).hostname or "").lower().rstrip(".")
        allowed_roots = {
            "Greenhouse": ("boards.greenhouse.io", "job-boards.greenhouse.io"),
            "Lever": ("jobs.lever.co",),
            "Ashby": ("jobs.ashbyhq.com",),
        }[package["application"]["ats_platform"]]
        final_url = urlparse(page.url)
        if final_url.scheme != "https" or final_url.port not in (None, 443) or not any(final_host == root or final_host.endswith("." + root) for root in allowed_roots):
            browser.close()
            raise ValueError("The employer page redirected outside the supported ATS host. No candidate data was filled.")

        # Upload only to visible file inputs whose surrounding label indicates a resume/CV.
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

        # Text inputs and textareas: only fill empty controls with a conservative label match.
        controls = page.locator("input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=checkbox]):not([type=radio]):not([type=password]), textarea")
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
                    filled.append(metadata.get("label") or metadata.get("name") or metadata.get("id") or "matched field")
            except Exception:
                skipped.append("one or more text fields could not be safely filled")

        # Select menus are filled only when an existing option exactly matches a known profile value.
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
                target = None
                normalized_value = re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
                for option_index in range(options.count()):
                    option = options.nth(option_index)
                    label = option.inner_text().strip()
                    normalized_label = re.sub(r"[^a-z0-9]+", " ", label.lower()).strip()
                    if normalized_label == normalized_value:
                        target = option.get_attribute("value")
                        break
                if target:
                    locator.select_option(value=target)
                    filled.append(metadata.get("label") or metadata.get("name") or metadata.get("id") or "matched dropdown")
            except Exception:
                skipped.append("one or more dropdowns need manual review")

        print("\nSR JobPilot autofill complete.")
        print("Fields filled:", len(filled))
        for item in filled:
            print(" -", item)
        print("Fields requiring manual review:", len(skipped))
        print("Manual review required. CAPTCHA, OTP, legal declarations and submit controls were not touched.")
        print("The browser will remain open. Review every field, then submit yourself if everything is correct.")
        input("Press Enter here after you have finished reviewing to close the browser...")
        browser.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python apply.py path/to/autofill-package.json")
    run(Path(sys.argv[1]).resolve())
