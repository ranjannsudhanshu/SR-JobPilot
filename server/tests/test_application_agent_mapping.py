import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "application-agent"))

from field_mapping import field_value


CANDIDATE = {
    "full_name": "Sudhanshu Ranjan",
    "email": "sudhanshu@example.com",
    "phone": "+919876543210",
    "linkedin": "https://linkedin.com/in/example",
    "portfolio": "https://github.com/example",
    "headline": "Cybersecurity Student",
    "summary": "Interested in security operations.",
    "education": "B.Tech CSE",
    "skills": "Python, networking",
    "experience": "Cybersecurity internship",
    "projects": "URL risk detector",
    "certifications": "Security fundamentals",
    "languages": "English, Hindi",
}


def test_maps_first_and_last_name_separately():
    assert field_value({"label": "First name"}, CANDIDATE) == "Sudhanshu"
    assert field_value({"label": "Last name"}, CANDIDATE) == "Ranjan"


def test_maps_contact_and_professional_fields():
    assert field_value({"label": "Email address"}, CANDIDATE) == CANDIDATE["email"]
    assert field_value({"label": "LinkedIn profile"}, CANDIDATE) == CANDIDATE["linkedin"]
    assert field_value({"label": "GitHub portfolio"}, CANDIDATE) == CANDIDATE["portfolio"]


def test_does_not_guess_sensitive_or_legal_answers():
    for label in ("Are you legally authorized to work?", "Do you require visa sponsorship?",
                  "I agree to the privacy policy", "Gender", "Disability status",
                  "Have you been convicted of a crime?", "Company name", "Recruiter name"):
        assert field_value({"label": label}, CANDIDATE) is None


def test_does_not_map_unrecognized_screening_questions():
    assert field_value({"label": "Why do you want to work here?"}, CANDIDATE) is None


def test_uses_aria_labelledby_text_for_matching():
    assert field_value({"aria": "Professional headline"}, CANDIDATE) == CANDIDATE["headline"]
