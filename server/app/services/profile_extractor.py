
import re


SECTION_ALIASES = {
    "education": [
        "education",
        "academic background",
        "educational qualification",
        "qualifications",
    ],
    "skills": [
        "skills",
        "technical skills",
        "core competencies",
        "key skills",
        "technologies",
    ],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "internship",
        "internships",
    ],
    "projects": [
        "projects",
        "academic projects",
        "personal projects",
        "project experience",
    ],
}

ALL_HEADINGS = {
    heading
    for headings in SECTION_ALIASES.values()
    for heading in headings
}

def normalize_heading(line: str) -> str:
    line = line.strip().lower()
    line = re.sub(r"[\s:|]+$", "", line)
    line = re.sub(r"[^a-z ]", "", line)
    return re.sub(r"\s+", " ", line)


def extract_sections(resume_text: str) -> dict:
    result = {
        "education": "",
        "skills": "",
        "experience": "",
        "projects": "",
    }

    current_section = None
    collected = {key: [] for key in result}

    for raw_line in resume_text.splitlines():
        line = raw_line.strip()

        if not line:
            continue

        heading = normalize_heading(line)
        matched_section = None

        for section, aliases in SECTION_ALIASES.items():
            if heading in aliases:
                matched_section = section
                break

        if matched_section:
            current_section = matched_section
            continue

        if heading in ALL_HEADINGS:
            current_section = None
            continue

        if current_section:
            collected[current_section].append(line)

    for section, lines in collected.items():
        result[section] = "\n".join(lines).strip()[:12000]

    return result


def extract_contact_details(resume_text: str) -> dict:
    email_match = re.search(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        resume_text,
        re.IGNORECASE,
    )

    phone_match = re.search(
        r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)",
        resume_text,
    )

    return {
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0).strip() if phone_match else None,
    }


def analyze_resume(resume_text: str) -> dict:
    sections = extract_sections(resume_text)
    contacts = extract_contact_details(resume_text)

    found_sections = [
        section
        for section, content in sections.items()
        if content
    ]

    return {
        **sections,
        "contact": contacts,
        "found_sections": found_sections,
        "needs_review": True,
    }
