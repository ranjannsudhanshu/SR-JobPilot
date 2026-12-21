from pathlib import Path

from fastapi import APIRouter, Body, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.career_profile import CareerProfile
from app.models.resume import ResumeDocument
from app.models.user import CandidateProfile, User
from app.services.profile_extractor import analyze_resume
from app.services.resumes import MAX_FILE_SIZE, extract_resume_text, resolve_resume_path, save_resume

router = APIRouter(prefix="/api/resume", tags=["Resume"])


def get_or_create_profile(db: Session, user_id: int, profile_id: int | None = None):
    if profile_id is not None:
        profile = db.query(CareerProfile).filter_by(id=profile_id, user_id=user_id).first()
        if not profile:
            raise HTTPException(404, "Selected career profile not found.")
        return profile
    profile = db.query(CareerProfile).filter_by(user_id=user_id).order_by(CareerProfile.is_default.desc(), CareerProfile.id.asc()).first()
    if not profile:
        profile = CareerProfile(user_id=user_id, profile_name="Primary Career Profile", is_default=True)
        legacy = db.query(CandidateProfile).filter_by(user_id=user_id).first()
        if legacy:
            for field in ("headline", "education", "skills", "experience", "projects", "preferred_location", "preferred_job_type"):
                setattr(profile, field, getattr(legacy, field, None))
        db.add(profile)
        db.flush()
        db.query(ResumeDocument).filter_by(user_id=user_id, career_profile_id=None).update({"career_profile_id": profile.id})
    return profile


def analyze_document(db: Session, current_user: User, document: ResumeDocument, profile_id: int | None = None):
    profile = get_or_create_profile(db, current_user.id, profile_id or document.career_profile_id)
    document.career_profile_id = profile.id
    extracted = analyze_resume(document.extracted_text)
    field_map = {
        "contact_name": "contact_name",
        "contact_email": "contact_email",
        "contact_phone": "contact_phone",
        "headline": "summary",
        "education": "education",
        "skills": "skills",
        "experience": "experience",
        "projects": "projects",
        "certifications": "certifications",
        "achievements": "achievements",
        "languages": "languages",
        "professional_links": "professional_links",
    }
    extracted["contact_name"] = extracted["contact"].get("name")
    extracted["contact_email"] = extracted["contact"].get("email")
    extracted["contact_phone"] = extracted["contact"].get("phone")
    extracted["professional_links"] = "\\n".join(extracted["contact"].get("professional_links") or [])
    for target, source in field_map.items():
        value = extracted.get(source)
        if isinstance(value, list):
            value = "\n".join(str(item) for item in value)
        if value:
            setattr(profile, target, value)
    db.commit()
    db.refresh(profile)
    return {
        "success": True,
        "message": "Resume analyzed and extracted details saved to its linked career profile. Review the result before applying.",
        "resume_id": document.id,
        "resume_filename": document.original_filename,
        "profile_id": profile.id,
        "profile_name": profile.profile_name,
        "candidate": {
            "full_name": current_user.full_name,
            "detected_name": extracted["contact"]["name"],
            "account_email": current_user.email,
            "resume_email": extracted["contact"]["email"],
            "phone": extracted["contact"]["phone"],
            "professional_links": extracted["contact"]["professional_links"],
            "summary": extracted["summary"],
            "education": extracted["education"],
            "skills": extracted["skills"],
            "experience": extracted["experience"],
            "projects": extracted["projects"],
            "certifications": extracted["certifications"],
            "achievements": extracted["achievements"],
            "languages": extracted["languages"],
            "found_sections": extracted["found_sections"],
            "needs_review": True,
        },
    }


@router.post("/upload", status_code=201)
async def upload_resume(
    file: UploadFile = File(...),
    profile_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing_count = db.query(ResumeDocument).filter(ResumeDocument.user_id == current_user.id).count()
    if existing_count >= 4:
        raise HTTPException(409, "Resume library limit reached. Delete one resume before uploading another.")
    original_filename = Path(file.filename or "").name
    if not original_filename:
        raise HTTPException(400, "Please select a resume file.")
    content = await file.read(MAX_FILE_SIZE + 1)
    await file.close()
    if not content:
        raise HTTPException(400, "The uploaded file is empty.")
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(413, "Maximum resume file size is 5 MB.")
    extracted_text, file_type = extract_resume_text(original_filename, content)
    profile = get_or_create_profile(db, current_user.id, profile_id)
    stored_filename, file_path = save_resume(current_user.id, file_type, content)
    document = ResumeDocument(
        user_id=current_user.id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        file_path=file_path,
        file_type=file_type,
        extracted_text=extracted_text,
        career_profile_id=profile.id,
    )
    legacy = db.query(CandidateProfile).filter_by(user_id=current_user.id).first()
    if not legacy:
        legacy = CandidateProfile(user_id=current_user.id)
        db.add(legacy)
    legacy.resume_path = file_path
    db.add(document)
    try:
        db.commit()
        db.refresh(document)
    except Exception:
        db.rollback()
        Path(file_path).unlink(missing_ok=True)
        raise HTTPException(500, "Resume could not be saved.")
    return {"success": True, "message": "Resume uploaded and linked to the selected career profile.", "resume": {
        "id": document.id, "filename": document.original_filename, "file_type": document.file_type,
        "text_characters": len(extracted_text), "text_preview": extracted_text[:1200],
        "career_profile_id": profile.id, "profile_name": profile.profile_name, "uploaded_at": document.uploaded_at,
    }}


@router.get("/latest")
def get_latest_resume(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    document = db.query(ResumeDocument).filter_by(user_id=current_user.id).order_by(ResumeDocument.uploaded_at.desc()).first()
    if not document:
        return {"success": True, "resume": None}
    return {"success": True, "resume": {
        "id": document.id, "filename": document.original_filename, "file_type": document.file_type,
        "text_characters": len(document.extracted_text), "text_preview": document.extracted_text[:1200],
        "career_profile_id": document.career_profile_id, "uploaded_at": document.uploaded_at,
    }}


@router.post("/analyze/{resume_id}")
def analyze_selected_resume(resume_id: int, profile_id: int | None = None, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    document = db.query(ResumeDocument).filter_by(id=resume_id, user_id=current_user.id).first()
    if not document:
        raise HTTPException(404, "Resume not found.")
    return analyze_document(db, current_user, document, profile_id)


@router.post("/analyze")
def analyze_latest_resume(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    document = db.query(ResumeDocument).filter_by(user_id=current_user.id).order_by(ResumeDocument.uploaded_at.desc()).first()
    if not document:
        raise HTTPException(404, "Please upload your resume first.")
    return analyze_document(db, current_user, document)


@router.get("/list")
def list_resumes(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(ResumeDocument).filter_by(user_id=current_user.id).order_by(ResumeDocument.uploaded_at.desc()).limit(50).all()
    profile_ids = {x.career_profile_id for x in rows if x.career_profile_id}
    profiles = {x.id: x.profile_name for x in db.query(CareerProfile).filter(CareerProfile.user_id == current_user.id, CareerProfile.id.in_(profile_ids)).all()} if profile_ids else {}
    return {"success": True, "resumes": [{
        "id": x.id, "filename": x.original_filename, "file_type": x.file_type,
        "text_characters": len(x.extracted_text or ""), "uploaded_at": x.uploaded_at,
        "career_profile_id": x.career_profile_id, "profile_name": profiles.get(x.career_profile_id),
    } for x in rows]}


@router.patch("/{resume_id}/profile")
def reassign_resume_profile(resume_id: int, payload: dict = Body(...), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    document = db.query(ResumeDocument).filter_by(id=resume_id, user_id=current_user.id).first()
    if not document:
        raise HTTPException(404, "Resume not found.")
    profile_id = payload.get("career_profile_id")
    profile = db.query(CareerProfile).filter_by(id=profile_id, user_id=current_user.id).first() if profile_id else None
    if not profile:
        raise HTTPException(404, "Career profile not found.")
    document.career_profile_id = profile.id
    db.commit()
    return {"success": True, "resume_id": document.id, "career_profile_id": profile.id, "profile_name": profile.profile_name}



@router.get("/{resume_id}/download")
def download_resume(resume_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Download only a resume owned by the authenticated user."""
    document = db.query(ResumeDocument).filter_by(id=resume_id, user_id=current_user.id).first()
    if not document:
        raise HTTPException(404, "Resume not found.")
    path = resolve_resume_path(current_user.id, document.file_path)
    if not path.is_file():
        raise HTTPException(404, "Resume file is no longer available. Please upload it again.")
    media_types = {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }
    return FileResponse(
        path=path,
        media_type=media_types.get(document.file_type, "application/octet-stream"),
        filename=Path(document.original_filename).name,
        headers={"Cache-Control": "private, no-store"},
    )


@router.delete("/{resume_id}")
def delete_resume(resume_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    document = db.query(ResumeDocument).filter_by(id=resume_id, user_id=current_user.id).first()
    if not document:
        raise HTTPException(404, "Resume not found.")
    path = resolve_resume_path(current_user.id, document.file_path)
    db.delete(document)
    legacy = db.query(CandidateProfile).filter_by(user_id=current_user.id).first()
    if legacy and legacy.resume_path == document.file_path:
        replacement = db.query(ResumeDocument).filter(ResumeDocument.user_id == current_user.id, ResumeDocument.id != resume_id).order_by(ResumeDocument.uploaded_at.desc()).first()
        legacy.resume_path = replacement.file_path if replacement else None
    db.commit()
    path.unlink(missing_ok=True)
    return {"success": True, "message": "Resume deleted."}
