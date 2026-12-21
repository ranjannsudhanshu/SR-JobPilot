import re

SECTION_ALIASES = {
    "summary": ["summary", "profile summary", "professional summary", "career objective", "objective", "about me", "profile"],
    "education": ["education", "academic background", "educational qualification", "qualifications", "academic qualifications", "education details"],
    "skills": ["skills", "technical skills", "core competencies", "key skills", "technologies", "technical expertise", "areas of expertise", "tools and technologies"],
    "experience": ["experience", "work experience", "professional experience", "employment history", "internship", "internships", "work history", "professional experience and internships"],
    "projects": ["projects", "academic projects", "personal projects", "project experience", "key projects"],
    "certifications": ["certification", "certifications", "certificates", "licenses", "licenses and certifications", "certifications and licenses", "professional certifications", "courses and certifications", "certification courses", "training and certifications", "training", "courses", "online courses"],
    "achievements": ["achievements", "awards", "honors", "honours", "accomplishments", "positions of responsibility", "extracurricular activities"],
    "languages": ["languages", "language proficiency", "known languages"],
}
ALL_HEADINGS = {heading for headings in SECTION_ALIASES.values() for heading in headings}


def normalize_heading(line: str) -> str:
    line = line.strip().lower()
    line = re.sub(r"^[#*•\-\s]+", "", line)
    line = re.sub(r"[\s:|]+$", "", line)
    line = re.sub(r"[^a-z &/]", "", line)
    line = re.sub(r"\s+", " ", line)
    return line.replace("&", "and").replace("/", " ")


def identify_heading(line: str):
    heading = normalize_heading(line)
    if heading in ALL_HEADINGS:
        return next((section for section, aliases in SECTION_ALIASES.items() if heading in aliases), None)
    # Resume headings often include a short suffix, e.g. "CERTIFICATIONS & TRAINING".
    for section, aliases in SECTION_ALIASES.items():
        if any(heading.startswith(alias + " ") for alias in aliases):
            return section
    return None


def extract_sections(resume_text: str) -> dict:
    result = {key: "" for key in SECTION_ALIASES}
    collected = {key: [] for key in SECTION_ALIASES}
    current_section = None
    for raw_line in resume_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        matched = identify_heading(line)
        if matched:
            current_section = matched
            continue
        # Stop a section when another recognized heading starts.
        if normalize_heading(line) in ALL_HEADINGS:
            current_section = None
            continue
        if current_section:
            collected[current_section].append(line)

    for section, lines in collected.items():
        result[section] = "\n".join(lines).strip()[:15000]

    # Certificates are frequently listed without a dedicated section heading.
    if not result["certifications"]:
        cert_lines = []
        patterns = re.compile(r"\b(certificat(?:e|ion)|credential|licensed|course completion|coursera|udemy|nptel|google career|microsoft learn|aws training|cisco networking academy|fortinet|comptia|isc2|prasunet|be10x)\b", re.I)
        for line in resume_text.splitlines():
            clean = line.strip(" •\t-")
            if clean and patterns.search(clean) and len(clean) < 500:
                cert_lines.append(clean)
        result["certifications"] = "\n".join(dict.fromkeys(cert_lines))[:10000]

    if not result["achievements"]:
        lines = [x.strip(" •\t-") for x in resume_text.splitlines() if re.search(r"\b(award|winner|ranked|achievement|hackathon|scholarship|finalist)\b", x, re.I)]
        result["achievements"] = "\n".join(dict.fromkeys(x for x in lines if x))[:8000]

    if not result["languages"]:
        lines = [x.strip(" •\t-") for x in resume_text.splitlines() if re.search(r"\b(english|hindi|punjabi|french|german|spanish|language proficiency)\b", x, re.I)]
        result["languages"] = "\n".join(dict.fromkeys(x for x in lines if x))[:3000]
    return result


def extract_contact_details(resume_text: str) -> dict:
    email_match = re.search(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", resume_text, re.I)
    phone_match = re.search(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)", resume_text)
    urls = re.findall(r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/|github\.com/)[^\s|,;]+", resume_text, re.I)
    first_lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    name = None
    for line in first_lines[:8]:
        if len(line) <= 70 and not re.search(r"@|https?://|\d{5,}|resume|curriculum vitae", line, re.I) and len(line.split()) <= 5:
            name = re.sub(r"[^A-Za-z .'-]", "", line).strip()
            if name:
                break
    return {
        "name": name,
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0).strip() if phone_match else None,
        "professional_links": list(dict.fromkeys(urls)),
    }


def analyze_resume(resume_text: str) -> dict:
    sections = extract_sections(resume_text)
    contacts = extract_contact_details(resume_text)
    found_sections = [section for section, content in sections.items() if content]
    return {**sections, "contact": contacts, "found_sections": found_sections, "needs_review": True}
