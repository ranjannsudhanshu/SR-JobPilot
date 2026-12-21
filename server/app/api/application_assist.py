import base64
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.automation import JobApplication
from app.models.career_profile import CareerProfile
from app.models.resume import ResumeDocument
from app.models.user import User
from app.services.application_assist import build_candidate_fields, detect_supported_ats
from app.services.resumes import resolve_resume_path


router = APIRouter(prefix="/api/automation/applications", tags=["Automatic application assistance"])


@router.get("/{application_id}/autofill-package")
def get_autofill_package(
    application_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Build a local-only autofill package; never submits the employer's application."""
    application = db.query(JobApplication).filter_by(
        id=application_id, user_id=current_user.id
    ).first()
    if not application:
        raise HTTPException(404, "Application not found.")

    if application.status not in {"planning", "needs_review", "approved_to_apply"}:
        raise HTTPException(409, "Only an application awaiting review can be prepared for autofill.")

    try:
        platform, host = detect_supported_ats(application.application_url)
    except ValueError as exc:
        raise HTTPException(422, str(exc))

    profile = db.query(CareerProfile).filter_by(
        id=application.career_profile_id, user_id=current_user.id
    ).first() if application.career_profile_id else None
    resume = db.query(ResumeDocument).filter_by(
        id=application.resume_document_id, user_id=current_user.id
    ).first() if application.resume_document_id else None
    if not profile:
        raise HTTPException(409, "Link a career profile before preparing automatic form filling.")
    if not resume or resume.career_profile_id != profile.id:
        raise HTTPException(409, "Select a resume linked to this career profile before preparing automatic form filling.")

    resume_path = resolve_resume_path(current_user.id, resume.file_path)
    if not resume_path.is_file():
        raise HTTPException(404, "The selected resume file is unavailable. Upload it again.")
    content = resume_path.read_bytes()
    if not content or len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "The selected resume must be a non-empty file no larger than 5 MB.")

    fields = build_candidate_fields(profile)
    if not fields.get("full_name") or not fields.get("email"):
        raise HTTPException(409, "Add your full name and email to the selected career profile first.")

    mime_type = (
        "application/pdf" if resume.file_type.lower() == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return {
        "success": True,
        "schema_version": 1,
        "application": {
            "id": application.id,
            "company": application.company,
            "job_title": application.job_title,
            "application_url": application.application_url,
            "ats_platform": platform,
            "allowed_hostname": host,
        },
        "candidate": fields,
        "resume": {
            "filename": Path(resume.original_filename).name,
            "mime_type": mime_type,
            "base64": base64.b64encode(content).decode("ascii"),
        },
        "automation_policy": {
            "fills_supported_contact_and_profile_fields": True,
            "uploads_selected_resume": True,
            "submits_form": False,
            "clicks_submit_or_apply": False,
            "handles_captcha_otp_or_legal_declarations": False,
            "user_must_review_every_field_and_submit_manually": True,
        },
        "notice": "This package contains private profile and resume data. Keep it on your device and delete it after use. The local agent fills supported fields but never submits the form.",
    }
