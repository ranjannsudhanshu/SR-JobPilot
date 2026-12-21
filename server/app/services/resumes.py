import io
import os
import re
import tempfile
import uuid
import zipfile
from pathlib import Path

from docx import Document
from fastapi import HTTPException

from app.core.config import settings
from pypdf import PdfReader

MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_PDF_PAGES = 30

_default_upload_dir = Path(__file__).resolve().parents[2] / "uploads" / "resumes"
_configured_upload_dir = Path(settings.resume_upload_dir).expanduser() if settings.resume_upload_dir else None
UPLOAD_DIR = (_configured_upload_dir if _configured_upload_dir and _configured_upload_dir.is_absolute() else (_default_upload_dir.parent.parent / _configured_upload_dir if _configured_upload_dir else _default_upload_dir))


def sanitize_resume_filename(filename: str | None) -> str:
    """Return a safe, bounded display filename independent of the host OS."""
    normalized = str(filename or "").replace("\\", "/")
    safe_name = normalized.rsplit("/", 1)[-1].strip()
    if not safe_name or safe_name in {".", ".."}:
        raise HTTPException(400, "Please select a resume file.")
    safe_name = re.sub(r'[\\x00-\\x1f\\x7f<>:"|?*]', "", safe_name)
    safe_name = safe_name.rstrip(" .")
    if not safe_name or safe_name in {".", ".."}:
        raise HTTPException(400, "Please select a valid resume filename.")
    suffix = Path(safe_name).suffix
    # An attacker-controlled, extremely long suffix must not defeat the filename cap.
    if len(suffix) > 16:
        suffix = ""
    if len(safe_name) > 255:
        original_suffix = Path(safe_name).suffix
        stem = safe_name[:-len(original_suffix)] if original_suffix else safe_name
        safe_name = stem[:255 - len(suffix)] + suffix
    return safe_name


def probe_upload_storage(upload_dir: Path | None = None) -> bool:
    """Verify the configured upload directory can complete a local write/read cycle."""
    directory = Path(upload_dir or UPLOAD_DIR)
    probe_path = None
    descriptor = None
    try:
        directory.mkdir(parents=True, exist_ok=True)
        descriptor, raw_path = tempfile.mkstemp(prefix=".sr-jobpilot-storage-check-", dir=str(directory))
        probe_path = Path(raw_path)
        with os.fdopen(descriptor, "wb") as probe_file:
            descriptor = None
            probe_file.write(b"sr-jobpilot-storage-check")
            probe_file.flush()
            os.fsync(probe_file.fileno())
        return probe_path.read_bytes() == b"sr-jobpilot-storage-check"
    except OSError:
        return False
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
        if probe_path is not None:
            try:
                probe_path.unlink(missing_ok=True)
            except OSError:
                pass


def extract_resume_text(filename: str, content: bytes) -> tuple[str, str]:
    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(400, "Invalid PDF file.")
        try:
            reader = PdfReader(io.BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise HTTPException(400, "Password-protected PDFs are not supported.")
            if len(reader.pages) > MAX_PDF_PAGES:
                raise HTTPException(400, "PDF cannot exceed 30 pages.")
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
            file_type = "pdf"
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(400, "Could not read this PDF.")

    elif extension == ".docx":
        if not zipfile.is_zipfile(io.BytesIO(content)):
            raise HTTPException(400, "Invalid DOCX file.")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                entries = archive.infolist()
                if len(entries) > 2000 or sum(item.file_size for item in entries) > 25 * 1024 * 1024:
                    raise HTTPException(413, "DOCX contents exceed the supported document limits.")
                if any(item.flag_bits & 0x1 for item in entries):
                    raise HTTPException(400, "Encrypted DOCX files are not supported.")
            document = Document(io.BytesIO(content))
            parts = [p.text for p in document.paragraphs]
            for table in document.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text for cell in row.cells))
            text = "\n".join(parts)
            file_type = "docx"
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(400, "Could not read this DOCX file.")
    else:
        raise HTTPException(415, "Only PDF and DOCX files are supported.")

    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 30:
        raise HTTPException(422, "No readable text found. Scanned PDFs may need OCR support.")
    return text[:200_000], file_type


def save_resume(user_id: int, extension: str, content: bytes) -> tuple[str, str]:
    """Atomically persist a validated resume so interrupted writes never leave partial files."""
    if extension not in {"pdf", "docx"}:
        raise HTTPException(415, "Only PDF and DOCX files are supported.")
    if not isinstance(content, bytes) or not content or len(content) > MAX_FILE_SIZE:
        raise HTTPException(400, "Resume content is empty or exceeds the 5 MB limit.")
    stored_filename = f"{uuid.uuid4().hex}.{extension}"
    user_folder = UPLOAD_DIR / f"user_{user_id}"
    user_folder.mkdir(parents=True, exist_ok=True)
    file_path = user_folder / stored_filename
    descriptor = None
    temporary_path = None
    try:
        descriptor, raw_path = tempfile.mkstemp(prefix=".resume-upload-", dir=str(user_folder))
        temporary_path = Path(raw_path)
        with os.fdopen(descriptor, "wb") as output:
            descriptor = None
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary_path, file_path)
        return stored_filename, str(file_path)
    except OSError:
        raise HTTPException(503, "Resume storage is temporarily unavailable. Please try again.")
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass


def resolve_resume_path(user_id: int, stored_path: str) -> Path:
    """Resolve a resume path only when it remains inside that user's storage folder."""
    user_folder = (UPLOAD_DIR / f"user_{user_id}").resolve()
    candidate = Path(stored_path).expanduser().resolve()
    try:
        candidate.relative_to(user_folder)
    except ValueError:
        raise HTTPException(400, "The stored resume path is outside your private storage area.")
    if candidate == user_folder:
        raise HTTPException(400, "The stored resume path is invalid.")
    return candidate
