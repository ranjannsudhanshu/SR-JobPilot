import re


PROTECTED_WORDS = re.compile(
    r"captcha|one.?time|otp|password|authorize|authorization|consent|"
    r"eligib|sponsor|visa|disabil|veteran|gender|race|ethnic|"
    r"criminal|background.?check|terms|privacy|agree|company|employer|"
    r"recruiter|referrer|emergency",
    re.I,
)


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
