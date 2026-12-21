from app.services.profile_extractor import analyze_resume
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.user import User, CandidateProfile
from app.models.resume import ResumeDocument
from app.services.resumes import (
    MAX_FILE_SIZE,
    extract_resume_text,
    save_resume,
)

router = APIRouter(prefix="/api/resume", tags=["Resume"])


@router.post("/upload", status_code=201)
async def upload_resume(
    file: UploadFile = File(...),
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

    extracted_text, file_type = extract_resume_text(
        original_filename,
        content,
    )

    stored_filename, file_path = save_resume(
        current_user.id,
        file_type,
        content,
    )

    document = ResumeDocument(
        user_id=current_user.id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        file_path=file_path,
        file_type=file_type,
        extracted_text=extracted_text,
    )

    profile = db.query(CandidateProfile).filter(
        CandidateProfile.user_id == current_user.id
    ).first()

    if not profile:
        profile = CandidateProfile(user_id=current_user.id)
        db.add(profile)

    profile.resume_path = file_path
    db.add(document)

    try:
        db.commit()
        db.refresh(document)
    except Exception:
        db.rollback()
        Path(file_path).unlink(missing_ok=True)
        raise HTTPException(500, "Resume could not be saved.")

    return {
        "success": True,
        "message": "Resume uploaded and text extracted successfully.",
        "resume": {
            "id": document.id,
            "filename": document.original_filename,
            "file_type": document.file_type,
            "text_characters": len(extracted_text),
            "text_preview": extracted_text[:1200],
            "uploaded_at": document.uploaded_at,
        },
    }


@router.get("/latest")
def get_latest_resume(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    document = (
        db.query(ResumeDocument)
        .filter(ResumeDocument.user_id == current_user.id)
        .order_by(ResumeDocument.uploaded_at.desc())
        .first()
    )

    if not document:
        return {"success": True, "resume": None}

    return {
        "success": True,
        "resume": {
            "id": document.id,
            "filename": document.original_filename,
            "file_type": document.file_type,
            "text_characters": len(document.extracted_text),
            "text_preview": document.extracted_text[:1200],
            "uploaded_at": document.uploaded_at,
        },
    }

@router.post("/analyze")
def analyze_latest_resume(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    document = (
        db.query(ResumeDocument)
        .filter(ResumeDocument.user_id == current_user.id)
        .order_by(ResumeDocument.uploaded_at.desc())
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Please upload your resume first.",
        )

    extracted = analyze_resume(document.extracted_text)

    profile = (
        db.query(CandidateProfile)
        .filter(CandidateProfile.user_id == current_user.id)
        .first()
    )

    if not profile:
        profile = CandidateProfile(user_id=current_user.id)
        db.add(profile)

    # Update only fields actually found in the resume.
    # Existing profile information is preserved when a section is missing.
    for field in ("education", "skills", "experience", "projects"):
        value = extracted[field]
        if value:
            setattr(profile, field, value)

    db.commit()
    db.refresh(profile)

    return {
        "success": True,
        "message": "Resume analysis completed. Please review the extracted information.",
        "resume_filename": document.original_filename,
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


@router.get("/list")
def list_resumes(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(ResumeDocument).filter(ResumeDocument.user_id == current_user.id).order_by(ResumeDocument.uploaded_at.desc()).limit(50).all()
    return {"success": True, "resumes": [{"id": x.id, "filename": x.original_filename, "file_type": x.file_type, "text_characters": len(x.extracted_text or ""), "uploaded_at": x.uploaded_at} for x in rows]}


@router.delete("/{resume_id}")
def delete_resume(resume_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    document = db.query(ResumeDocument).filter(ResumeDocument.id == resume_id, ResumeDocument.user_id == current_user.id).first()
    if not document:
        raise HTTPException(404, "Resume not found.")
    path = Path(document.file_path)
    db.delete(document)
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == current_user.id).first()
    if profile and profile.resume_path == document.file_path:
        replacement = db.query(ResumeDocument).filter(ResumeDocument.user_id == current_user.id, ResumeDocument.id != resume_id).order_by(ResumeDocument.uploaded_at.desc()).first()
        profile.resume_path = replacement.file_path if replacement else None
    db.commit()
    path.unlink(missing_ok=True)
    return {"success": True, "message": "Resume deleted."}
