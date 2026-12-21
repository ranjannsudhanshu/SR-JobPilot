from types import SimpleNamespace

import pytest

from app.services.application_assist import build_candidate_fields, detect_supported_ats


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://boards.greenhouse.io/acme/jobs/123", "Greenhouse"),
        ("https://job-boards.greenhouse.io/acme/jobs/123", "Greenhouse"),
        ("https://jobs.lever.co/acme/123", "Lever"),
        ("https://jobs.ashbyhq.com/acme/123", "Ashby"),
    ],
)
def test_detect_supported_ats(url, expected):
    platform, host = detect_supported_ats(url)
    assert platform == expected
    assert host in url


@pytest.mark.parametrize(
    "url",
    [
        "http://boards.greenhouse.io/acme/jobs/123",
        "https://boards.greenhouse.io.evil.example/jobs/123",
        "https://user:pass@jobs.lever.co/acme/123",
        "https://example.com/jobs/123",
        "https://boards.greenhouse.io:8443/acme/jobs/123",
        "https://boards.greenhouse.io:bad/acme/jobs/123",
        "https://[invalid/jobs/123",
        "",
        None,
    ],
)
def test_detect_supported_ats_rejects_unsafe_or_unsupported_urls(url):
    with pytest.raises(ValueError):
        detect_supported_ats(url)


def test_build_candidate_fields_maps_only_available_candidate_data():
    profile = SimpleNamespace(
        contact_name="Sudhanshu Ranjan",
        contact_email="candidate@example.com",
        contact_phone="+91 9876543210",
        headline="Cybersecurity Student",
        summary="Interested in security operations.",
        education="B.Tech CSE",
        skills="Python, networking",
        experience="Cybersecurity internship",
        projects="URL risk detector",
        certifications="Security fundamentals",
        languages="English, Hindi",
        preferred_location="Ludhiana",
        professional_links="https://linkedin.com/in/example\nhttps://github.com/example",
    )
    fields = build_candidate_fields(profile)
    assert fields["full_name"] == "Sudhanshu Ranjan"
    assert fields["email"] == "candidate@example.com"
    assert fields["linkedin"] == "https://linkedin.com/in/example"
    assert fields["portfolio"] == "https://github.com/example"
    assert "website" not in fields


def test_build_candidate_fields_omits_empty_values():
    profile = SimpleNamespace(
        contact_name=None, contact_email=None, contact_phone=None, headline=None,
        summary=None, education=None, skills=None, experience=None, projects=None,
        certifications=None, languages=None, preferred_location=None, professional_links=None,
    )
    assert build_candidate_fields(profile) == {}
