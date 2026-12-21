from urllib.parse import urlparse


SUPPORTED_ATS_HOSTS = {
    "Greenhouse": ("boards.greenhouse.io", "job-boards.greenhouse.io",),
    "Lever": ("jobs.lever.co",),
    "Ashby": ("jobs.ashbyhq.com",),
}


def detect_supported_ats(application_url: str | None) -> tuple[str, str]:
    """Return the supported ATS and hostname; reject unsafe or unsupported URLs."""
    if not application_url:
        raise ValueError("An application URL is required.")
    try:
        parsed = urlparse(application_url.strip())
        host = (parsed.hostname or "").lower().rstrip(".")
    except ValueError:
        raise ValueError("Only valid HTTPS employer application URLs are supported.")
    try:
        port = parsed.port
    except ValueError:
        raise ValueError("Only valid HTTPS employer application URLs are supported.")
    if parsed.scheme != "https" or not host or "." not in host or parsed.username or parsed.password or port not in (None, 443):
        raise ValueError("Only valid HTTPS employer application URLs are supported.")
    for platform, roots in SUPPORTED_ATS_HOSTS.items():
        if any(host == root or host.endswith("." + root) for root in roots):
            return platform, host
    raise ValueError("Automatic form filling currently supports Greenhouse, Lever and Ashby application pages only.")


def build_candidate_fields(profile) -> dict[str, str]:
    """Create conservative, reviewable field values from a user's own career profile."""
    values = {
        "full_name": profile.contact_name,
        "email": profile.contact_email,
        "phone": profile.contact_phone,
        "headline": profile.headline,
        "summary": profile.summary or profile.headline,
        "education": profile.education,
        "skills": profile.skills,
        "experience": profile.experience,
        "projects": profile.projects,
        "certifications": profile.certifications,
        "languages": profile.languages,
        "linkedin": None,
        "portfolio": None,
        "website": None,
    }
    links = profile.professional_links or ""
    for line in links.splitlines():
        candidate = line.strip()
        lower = candidate.lower()
        if not candidate:
            continue
        if "linkedin.com" in lower and not values["linkedin"]:
            values["linkedin"] = candidate
        elif any(part in lower for part in ("github.com", "portfolio", "website")) and not values["portfolio"]:
            values["portfolio"] = candidate
        elif not values["website"] and candidate.startswith(("https://", "http://")):
            values["website"] = candidate
    return {key: str(value).strip() for key, value in values.items() if value and str(value).strip()}
