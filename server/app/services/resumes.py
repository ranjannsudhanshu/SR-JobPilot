
import io
import re
import os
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



def probe_upload_storage(upload_dir: Path | None = None) -> bool:
    """Verify the configured upload directory can complete a durable local write/read cycle."""
    directory = Path(upload_dir or UPLOAD_DIR)
    probe_path = None
    try:
        directory.mkdir(parents=True, exist_ok=True)
        descriptor, raw_path = tempfile.mkstemp(prefix=".sr-jobpilot-storage-check-", dir=str(directory))
        probe_path = Path(raw_path)
        with os.fdopen(descriptor, "wb") as probe_file:
            probe_file.write(b"sr-jobpilot-storage-check")
            probe_file.flush()
            os.fsync(probe_file.fileno())
        return probe_path.read_bytes() == b"sr-jobpilot-storage-check"
    except OSError:
        return False
    finally:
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

            text = "\n".join(
                page.extract_text() or "" for page in reader.pages
            )
            file_type = "pdf"

        except HTTPException:
            raise
        except Exception:
            raise HTTPException(400, "Could not read this PDF.")

    elif extension == ".docx":
        if not zipfile.is_zipfile(io.BytesIO(content)):
            raise HTTPException(400, "Invalid DOCX file.")

        try:
            document = Document(io.BytesIO(content))
            parts = [p.text for p in document.paragraphs]

            for table in document.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text for cell in row.cells))

            text = "\n".join(parts)
            file_type = "docx"

        except Exception:
            raise HTTPException(400, "Could not read this DOCX file.")

    else:
        raise HTTPException(415, "Only PDF and DOCX files are supported.")

    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    if len(text) < 30:
        raise HTTPException(
            422,
            "No readable text found. Scanned PDFs may need OCR support.",
        )

    return text[:200_000], file_type


def save_resume(user_id: int, extension: str, content: bytes) -> tuple[str, str]:
    stored_filename = f"{uuid.uuid4().hex}.{extension}"
    user_folder = UPLOAD_DIR / f"user_{user_id}"
    user_folder.mkdir(parents=True, exist_ok=True)

    file_path = user_folder / stored_filename
    file_path.write_bytes(content)

    return stored_filename, str(file_path)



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
