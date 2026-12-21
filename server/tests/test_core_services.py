from io import BytesIO
from pathlib import Path

import pytest
from docx import Document
from fastapi import HTTPException

from app.services.jobs import _normalize, _posting_age_days, _safe_job_url, calculate_match
from app.services.resumes import extract_resume_text
from app.services.skill_extraction import extract_skills


def test_safe_job_url_preserves_query_and_normalizes_host():
    assert _safe_job_url("HTTPS://Example.COM/jobs/123?source=feed#details") == "https://example.com/jobs/123?source=feed"


@pytest.mark.parametrize("url", [
    "http://example.com/job/1", "javascript:alert(1)",
    "https://user:password@example.com/job/1", "https://localhost/job/1",
    "https://example.com:invalid/job/1", "", "x" * 2001,
])
def test_safe_job_url_rejects_unsafe_or_malformed_urls(url):
    assert _safe_job_url(url) is None


def test_normalize_drops_listing_with_unsafe_apply_url():
    item = {"position": "Security Analyst", "company": "Example", "url": "http://example.com/apply", "location": "Remote", "description": "Security monitoring"}
    assert _normalize(item, "RemoteOK") is None


def test_normalize_keeps_https_application_url_query():
    item = {"position": "Security Analyst", "company": "Example", "url": "https://jobs.example.com/apply?id=42&source=feed", "location": "Remote", "description": "Security monitoring"}
    job = _normalize(item, "RemoteOK")
    assert job is not None
    assert job["url"] == "https://jobs.example.com/apply?id=42&source=feed"


def test_posting_age_handles_invalid_and_future_dates():
    assert _posting_age_days("not-a-date") is None
    assert _posting_age_days("2999-01-01T00:00:00Z") == 0


def test_role_and_skill_match_rewards_relevant_entry_level_listing():
    job = {"title": "Junior Cybersecurity Analyst Intern", "description": "Work with SIEM, network security and incident response.", "tags": ["SOC"], "job_types": ["Internship"]}
    assert calculate_match(job, ["siem", "network security"], ["cybersecurity", "intern"]) >= 85


def test_extract_resume_text_from_docx():
    document = Document()
    document.add_heading("Resume", level=1)
    document.add_paragraph("Candidate skills Python networking cybersecurity projects education experience.")
    buffer = BytesIO()
    document.save(buffer)
    extracted, file_type = extract_resume_text("candidate.docx", buffer.getvalue())
    assert file_type == "docx"
    assert "cybersecurity" in extracted.lower()


def test_resume_extractor_rejects_unsupported_and_invalid_files():
    with pytest.raises(HTTPException) as unsupported:
        extract_resume_text("resume.txt", b"plain text that is long enough to read")
    assert unsupported.value.status_code == 415
    with pytest.raises(HTTPException) as invalid_pdf:
        extract_resume_text("resume.pdf", b"not a pdf")
    assert invalid_pdf.value.status_code == 400



def test_resume_path_must_stay_inside_own_user_folder(tmp_path, monkeypatch):
    import app.services.resumes as resume_service

    monkeypatch.setattr(resume_service, "UPLOAD_DIR", tmp_path / "resumes")
    own_folder = tmp_path / "resumes" / "user_7"
    own_folder.mkdir(parents=True)
    owned_file = own_folder / "resume.pdf"
    owned_file.write_bytes(b"%PDF-test")
    assert resume_service.resolve_resume_path(7, str(owned_file)) == owned_file.resolve()

    outside_file = tmp_path / "private.txt"
    outside_file.write_text("do not expose")
    with pytest.raises(HTTPException) as outside:
        resume_service.resolve_resume_path(7, str(outside_file))
    assert outside.value.status_code == 400


def test_resume_path_rejects_another_users_folder(tmp_path, monkeypatch):
    import app.services.resumes as resume_service

    monkeypatch.setattr(resume_service, "UPLOAD_DIR", tmp_path / "resumes")
    other_folder = tmp_path / "resumes" / "user_8"
    other_folder.mkdir(parents=True)
    other_file = other_folder / "resume.pdf"
    other_file.write_bytes(b"%PDF-test")
    with pytest.raises(HTTPException):
        resume_service.resolve_resume_path(7, str(other_file))


@pytest.mark.parametrize("item,expected", [
    ({"title":"Security Analyst Intern","companyName":"Example Security","jobUrl":"https://jobs.ashbyhq.com/example/123","location":"Remote - India","isRemote":True,"descriptionHtml":"<p>Monitor SIEM alerts and investigate incidents.</p>","publishedAt":"2026-12-20T10:00:00Z","employmentType":"Internship","department":"Security","team":"SOC"},{"company":"Example Security","remote":True,"job_types":["Internship"],"tags":["Security","SOC"]}),
])
def test_normalize_ashby_public_job(item, expected):
    job = _normalize(item, "Ashby:example")
    assert job is not None
    for key, value in expected.items():
        assert job[key] == value
    assert job["source"] == "Ashby:example"
    assert "Monitor SIEM alerts" in job["description"]


def test_normalize_ashby_rejects_non_https_apply_url():
    item = {"title":"Security Intern","companyName":"Example","jobUrl":"http://jobs.example.com/1"}
    assert _normalize(item, "Ashby:example") is None



def test_resume_skill_extraction_finds_skills_in_normal_prose():
    text = (
        "Built projects using Python, JavaScript, React and FastAPI. "
        "Worked with PostgreSQL, Docker, Linux, networking, SIEM and Wireshark."
    )
    skills = extract_skills(text)
    assert {"python", "javascript", "react", "fastapi", "postgresql", "docker", "linux", "networking", "siem", "wireshark"} <= set(skills)


def test_resume_skill_extraction_does_not_confuse_java_with_javascript():
    assert extract_skills("Experience with JavaScript and TypeScript") == ["javascript", "typescript"]


def test_resume_skill_extraction_handles_empty_text_and_limits():
    assert extract_skills("") == []
    assert len(extract_skills("Python JavaScript React Docker Linux", limit=2)) == 2


def test_match_scoring_uses_whole_skill_terms_not_substrings():
    job = {"title": "Frontend Engineer", "description": "Built apps with JavaScript and NoSQL databases.", "tags": [], "job_types": []}
    assert calculate_match(job, ["java", "sql"]) == 0
    assert calculate_match(job, ["javascript", "nosql"]) == 60


def test_match_scoring_supports_punctuation_heavy_skill_terms():
    job = {"title": "Security Engineer", "description": "Used C++ and TCP/IP in network projects.", "tags": [], "job_types": []}
    assert calculate_match(job, ["c++", "tcp/ip"]) == 60


def test_provider_failure_classification_is_safe_and_actionable():
    import httpx
    from app.services.jobs import _provider_error_code

    request = httpx.Request("GET", "https://jobs.example.com")
    response = httpx.Response(429, request=request)
    assert _provider_error_code(httpx.TimeoutException("private timeout detail")) == "timeout"
    assert _provider_error_code(httpx.HTTPStatusError("private body", request=request, response=response)) == "http_429"
    assert _provider_error_code(httpx.ConnectError("private host detail")) == "network_error"
    assert _provider_error_code(ValueError("private response body")) == "invalid_response"


def test_resume_path_rejects_symlink_escape(tmp_path, monkeypatch):
    import app.services.resumes as resume_service

    monkeypatch.setattr(resume_service, "UPLOAD_DIR", tmp_path / "resumes")
    user_folder = tmp_path / "resumes" / "user_7"
    user_folder.mkdir(parents=True)
    outside_file = tmp_path / "outside.pdf"
    outside_file.write_bytes(b"private")
    link = user_folder / "linked.pdf"
    try:
        link.symlink_to(outside_file)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are not available in this environment.")

    with pytest.raises(HTTPException) as escaped:
        resume_service.resolve_resume_path(7, str(link))
    assert escaped.value.status_code == 400



def test_resume_storage_probe_completes_write_read_and_cleanup(tmp_path):
    from app.services.resumes import probe_upload_storage

    storage = tmp_path / "resume-storage"
    assert probe_upload_storage(storage) is True
    assert list(storage.iterdir()) == []


def test_resume_storage_probe_fails_when_path_is_not_a_directory(tmp_path):
    from app.services.resumes import probe_upload_storage

    not_a_directory = tmp_path / "ordinary-file"
    not_a_directory.write_text("not a directory")
    assert probe_upload_storage(not_a_directory) is False



def test_resume_filename_sanitization_is_cross_platform_and_bounded():
    from app.services.resumes import sanitize_resume_filename

    assert sanitize_resume_filename(r"..\\private\\candidate.pdf") == "candidate.pdf"
    assert sanitize_resume_filename("/tmp/candidate.docx") == "candidate.docx"
    assert len(sanitize_resume_filename("a" * 300 + ".pdf")) == 255
    with pytest.raises(HTTPException):
        sanitize_resume_filename(r"..\\..\\")


def test_resume_storage_writes_atomically_and_rejects_unsupported_extension(tmp_path, monkeypatch):
    import app.services.resumes as resume_service

    monkeypatch.setattr(resume_service, "UPLOAD_DIR", tmp_path / "resumes")
    filename, stored_path = resume_service.save_resume(42, "pdf", b"%PDF-validated-content")
    path = resume_service.resolve_resume_path(42, stored_path)
    assert path.name == filename
    assert path.read_bytes() == b"%PDF-validated-content"
    assert list(path.parent.glob(".resume-upload-*")) == []
    with pytest.raises(HTTPException) as unsupported:
        resume_service.save_resume(42, "exe", b"unsafe")
    assert unsupported.value.status_code == 415


def test_docx_extractor_rejects_excessive_uncompressed_archive(tmp_path):
    import io
    import zipfile
    from app.services.resumes import extract_resume_text

    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as output:
        output.writestr("word/document.xml", b"x" * (26 * 1024 * 1024))
    with pytest.raises(HTTPException) as too_large:
        extract_resume_text("resume.docx", archive.getvalue())
    assert too_large.value.status_code == 413



def test_resume_filename_sanitization_removes_windows_unsafe_characters_and_bounds_long_suffix():
    from app.services.resumes import sanitize_resume_filename

    cleaned = sanitize_resume_filename('candidate<>:"|?*.pdf')
    assert cleaned == "candidate.pdf"
    long_suffix = "resume." + ("x" * 300)
    result = sanitize_resume_filename(long_suffix)
    assert len(result) <= 255
    assert not result.endswith("x" * 300)


def test_docx_extractor_rejects_excessive_archive_entry_count():
    import io
    import zipfile
    from app.services.resumes import extract_resume_text

    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as output:
        for index in range(2001):
            output.writestr(f"entry-{index}.txt", b"x")
    with pytest.raises(HTTPException) as too_many:
        extract_resume_text("resume.docx", archive.getvalue())
    assert too_many.value.status_code == 413



def test_resume_download_returns_private_file_response_for_owner(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import app.services.resumes as resume_service
    from app.api.resume import download_resume
    from fastapi.responses import FileResponse

    monkeypatch.setattr(resume_service, "UPLOAD_DIR", tmp_path / "resumes")
    user_folder = tmp_path / "resumes" / "user_21"
    user_folder.mkdir(parents=True)
    resume_file = user_folder / "stored.pdf"
    resume_file.write_bytes(b"%PDF-private")
    document = SimpleNamespace(
        id=9, user_id=21, file_path=str(resume_file),
        file_type="pdf", original_filename="Candidate Resume.pdf",
    )

    class Query:
        def filter_by(self, **kwargs):
            assert kwargs == {"id": 9, "user_id": 21}
            return self

        def first(self):
            return document

    class Database:
        def query(self, model):
            return Query()

    response = download_resume(9, SimpleNamespace(id=21), Database())
    assert isinstance(response, FileResponse)
    assert Path(response.path) == resume_file.resolve()
    assert response.media_type == "application/pdf"
    assert response.headers["cache-control"] == "private, no-store"
    assert "Candidate%20Resume.pdf" in response.headers["content-disposition"]


def test_resume_download_does_not_disclose_missing_or_other_users_resume(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    import app.services.resumes as resume_service
    from app.api.resume import download_resume

    monkeypatch.setattr(resume_service, "UPLOAD_DIR", tmp_path / "resumes")

    class Query:
        def filter_by(self, **kwargs):
            assert kwargs == {"id": 77, "user_id": 21}
            return self

        def first(self):
            return None

    class Database:
        def query(self, model):
            return Query()

    with pytest.raises(HTTPException) as missing:
        download_resume(77, SimpleNamespace(id=21), Database())
    assert missing.value.status_code == 404


def test_resume_download_returns_404_when_owned_file_is_missing(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    import app.services.resumes as resume_service
    from app.api.resume import download_resume

    monkeypatch.setattr(resume_service, "UPLOAD_DIR", tmp_path / "resumes")
    user_folder = tmp_path / "resumes" / "user_21"
    user_folder.mkdir(parents=True)
    document = SimpleNamespace(
        id=9, user_id=21, file_path=str(user_folder / "deleted.pdf"),
        file_type="pdf", original_filename="Candidate.pdf",
    )

    class Query:
        def filter_by(self, **kwargs):
            return self

        def first(self):
            return document

    class Database:
        def query(self, model):
            return Query()

    with pytest.raises(HTTPException) as missing_file:
        download_resume(9, SimpleNamespace(id=21), Database())
    assert missing_file.value.status_code == 404



def test_gmail_refresh_token_encryption_round_trip_and_invalid_key(monkeypatch):
    from cryptography.fernet import Fernet
    from app.core.config import settings
    from app.services.gmail_jobs import encrypt_refresh_token, decrypt_refresh_token

    monkeypatch.setattr(settings, "gmail_token_encryption_key", Fernet.generate_key().decode())
    encrypted = encrypt_refresh_token("refresh-token-secret")
    assert encrypted != "refresh-token-secret"
    assert decrypt_refresh_token(encrypted) == "refresh-token-secret"


def test_gmail_refresh_token_decryption_rejects_tampering(monkeypatch):
    from cryptography.fernet import Fernet
    from fastapi import HTTPException
    from app.core.config import settings
    from app.services.gmail_jobs import decrypt_refresh_token

    monkeypatch.setattr(settings, "gmail_token_encryption_key", Fernet.generate_key().decode())
    with pytest.raises(HTTPException) as invalid:
        decrypt_refresh_token("not-a-valid-fernet-token")
    assert invalid.value.status_code == 503


@pytest.mark.parametrize("subject,body,expected", [
    ("Interview invitation", "We would like to meet you", "interview"),
    ("Application update", "Unfortunately, we are not moving forward", "rejection"),
    ("Your application", "Thank you for applying; next steps soon", "hr_reply"),
    ("Weekly newsletter", "Company news and product updates", None),
])
def test_gmail_hr_message_classification(subject, body, expected):
    from app.services.gmail_jobs import classify_hr_message

    assert classify_hr_message(subject, body) == expected


def test_gmail_message_text_decodes_plain_text_and_strips_html():
    import base64
    from app.services.gmail_jobs import message_text

    plain = base64.urlsafe_b64encode(b"Interview details").decode().rstrip("=")
    html_body = base64.urlsafe_b64encode(b"<p>Hello <b>candidate</b></p><script>alert(1)</script>").decode().rstrip("=")
    payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {"mimeType": "text/plain", "body": {"data": plain}},
            {"mimeType": "text/html", "body": {"data": html_body}},
        ],
    }
    result = message_text(payload)
    assert "Interview details" in result
    assert "Hello" in result and "candidate" in result
    assert "alert(1)" not in result


def test_account_email_fails_closed_when_smtp_is_not_configured(monkeypatch):
    from fastapi import HTTPException
    from app.core.config import settings
    from app.services.account_email import send_account_email

    for name in ("smtp_host", "smtp_username", "smtp_password", "smtp_from_email"):
        monkeypatch.setattr(settings, name, None)
    with pytest.raises(HTTPException) as unavailable:
        send_account_email("candidate@example.com", "Verify", "Your code is 123456")
    assert unavailable.value.status_code == 503


def test_local_rate_limit_bucket_cleanup_removes_expired_client_keys():
    from collections import deque
    from app.core.rate_limit import _BUCKETS, _cleanup_local_buckets

    now = 10000.0
    expired = ("/api/auth/login", "192.0.2.10")
    active = ("/api/auth/login", "192.0.2.11")
    _BUCKETS[expired] = deque([now - 61])
    _BUCKETS[active] = deque([now - 5])
    try:
        _cleanup_local_buckets(now)
        assert expired not in _BUCKETS
        assert active in _BUCKETS
    finally:
        _BUCKETS.pop(expired, None)
        _BUCKETS.pop(active, None)


def test_production_readiness_blocks_when_email_delivery_is_missing(monkeypatch):
    import json
    import app.main as main_module
    from app.core.config import settings

    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "smtp_host", None)
    monkeypatch.setattr(settings, "smtp_username", None)
    monkeypatch.setattr(settings, "smtp_password", None)
    monkeypatch.setattr(settings, "smtp_from_email", None)
    monkeypatch.setattr(settings, "resume_storage_persistent", True)
    monkeypatch.setattr(settings, "resume_upload_dir", "/var/data/resumes")
    monkeypatch.setattr(main_module, "probe_upload_storage", lambda _path: True)
    response = main_module.readiness()
    payload = json.loads(response.body)
    assert response.status_code == 503
    assert "production_email_delivery_required" in payload["blocking_issues"]


@pytest.mark.parametrize("source,item,expected_location,expected_tags", [
    ("Greenhouse:example", {
        "title": "Security Intern", "absolute_url": "https://boards.greenhouse.io/example/jobs/1",
        "location": "Remote - India", "content": {"unexpected": "object"},
        "departments": [{"name": "Security"}],
    }, "Remote - India", ["Security"]),
    ("Lever:example", {
        "text": "SOC Analyst Intern", "hostedUrl": "https://jobs.lever.co/example/1",
        "categories": ["unexpected", "shape"], "descriptionPlain": "Monitor SIEM",
    }, "Not specified", []),
    ("RemoteOK", {
        "position": "Python Developer Intern", "url": "https://jobs.example.com/1",
        "location": "Remote", "tags": "python",
    }, "Remote", ["python"]),
])
def test_job_normalization_handles_inconsistent_public_provider_fields(
    source, item, expected_location, expected_tags
):
    job = _normalize(item, source)

    assert job is not None
    assert job["location"] == expected_location
    assert job["tags"] == expected_tags
    assert isinstance(job["job_types"], list)
    assert isinstance(job["description"], str)
