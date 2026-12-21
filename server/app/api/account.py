from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.saved_job import SavedJob
from app.models.user import CandidateProfile, User
from app.models.career_profile import CareerProfile
from app.models.resume import ResumeDocument
from app.models.automation import GmailConnection, JobApplication, JobLead
from app.models.discovered_job import DiscoveredJob
from app.models.reporting import FollowUpTask, HRMessage, JobDiscoveryRun
from app.models.agent_settings import AgentSettings
from app.core.security import verify_password
from app.services.resumes import UPLOAD_DIR

router = APIRouter(prefix="/api/account", tags=["Account workspace"])


class PreferencesUpdate(BaseModel):
    headline: str | None = Field(default=None, max_length=250)
    skills: str | None = Field(default=None, max_length=5000)
    preferred_location: str | None = Field(default=None, max_length=150)
    preferred_job_type: str | None = Field(default=None, max_length=100)


class SavedJobCreate(BaseModel):
    job_source: str = Field(min_length=1, max_length=80)
    external_job_id: str = Field(min_length=1, max_length=500)
    title: str = Field(min_length=1, max_length=300)
    company: str = Field(min_length=1, max_length=250)
    location: str = Field(default="", max_length=250)
    job_url: HttpUrl


@router.get("/preferences")
def get_preferences(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(CandidateProfile).filter_by(user_id=current_user.id).first()
    if not profile:
        return {"success": True, "preferences": {}}
    return {"success": True, "preferences": {
        "headline": profile.headline, "skills": profile.skills,
        "preferred_location": profile.preferred_location,
        "preferred_job_type": profile.preferred_job_type,
    }}


@router.put("/preferences")
def update_preferences(data: PreferencesUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(CandidateProfile).filter_by(user_id=current_user.id).first()
    if not profile:
        profile = CandidateProfile(user_id=current_user.id)
        db.add(profile)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, key, value)
    db.commit()
    return {"success": True, "preferences": data.model_dump()}


@router.get("/saved-jobs")
def list_saved_jobs(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(SavedJob).filter_by(user_id=current_user.id).order_by(SavedJob.created_at.desc()).limit(500).all()
    return {"success": True, "jobs": [{
        "id": row.id, "job_source": row.job_source, "external_job_id": row.external_job_id,
        "title": row.title, "company": row.company, "location": row.location,
        "job_url": row.job_url, "created_at": row.created_at,
    } for row in rows]}


@router.post("/saved-jobs", status_code=201)
def save_job(data: SavedJobCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    existing = db.query(SavedJob).filter_by(user_id=current_user.id, job_source=data.job_source, external_job_id=data.external_job_id).first()
    if existing:
        return {"success": True, "saved": True, "id": existing.id, "already_saved": True}
    row = SavedJob(user_id=current_user.id, **{**data.model_dump(exclude={"job_url"}), "job_url": str(data.job_url)})
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This job is already saved.")
    return {"success": True, "saved": True, "id": row.id}


@router.delete("/saved-jobs/{saved_job_id}")
def remove_saved_job(saved_job_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.query(SavedJob).filter_by(id=saved_job_id, user_id=current_user.id).first()
    if not row:
        raise HTTPException(404, "Saved job not found.")
    db.delete(row)
    db.commit()
    return {"success": True, "saved": False}



def _export_rows(query, model, exclude=()):
    rows = query.limit(5000).all()
    excluded = set(exclude)
    return [
        {column.name: getattr(row, column.name) for column in model.__table__.columns if column.name not in excluded}
        for row in rows
    ]


@router.get("/export")
def export_account_data(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return the authenticated user's workspace data without credentials or server file paths."""
    uid = current_user.id
    connection = db.query(GmailConnection).filter_by(user_id=uid).first()
    return {
        "success": True,
        "export_version": 1,
        "exported_at": datetime.now(timezone.utc),
        "account": {
            "full_name": current_user.full_name,
            "email": current_user.email,
            "created_at": current_user.created_at,
        },
        "candidate_profile": _export_rows(db.query(CandidateProfile).filter_by(user_id=uid), CandidateProfile, ("resume_path",)),
        "career_profiles": _export_rows(db.query(CareerProfile).filter_by(user_id=uid), CareerProfile),
        "resumes": _export_rows(db.query(ResumeDocument).filter_by(user_id=uid), ResumeDocument, ("file_path", "stored_filename")),
        "saved_jobs": _export_rows(db.query(SavedJob).filter_by(user_id=uid), SavedJob),
        "discovered_jobs": _export_rows(db.query(DiscoveredJob).filter_by(user_id=uid), DiscoveredJob),
        "job_leads": _export_rows(db.query(JobLead).filter_by(user_id=uid), JobLead),
        "applications": _export_rows(db.query(JobApplication).filter_by(user_id=uid), JobApplication),
        "follow_ups": _export_rows(db.query(FollowUpTask).filter_by(user_id=uid), FollowUpTask),
        "hr_messages": _export_rows(db.query(HRMessage).filter_by(user_id=uid), HRMessage),
        "job_discovery_runs": _export_rows(db.query(JobDiscoveryRun).filter_by(user_id=uid), JobDiscoveryRun),
        "agent_settings": _export_rows(db.query(AgentSettings).filter_by(user_id=uid), AgentSettings),
        "gmail_connection": {"connected": bool(connection), "email": connection.gmail_email if connection else None},
        "security_note": "Passwords, OAuth refresh tokens, encryption keys and server file paths are intentionally excluded.",
    }


class AccountDeleteRequest(BaseModel):
    password: str = Field(min_length=8, max_length=256)
    confirmation: str = Field(min_length=6, max_length=20)


@router.delete("")
def delete_account(
    data: AccountDeleteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanently delete the authenticated user's workspace after password confirmation."""
    if data.confirmation != "DELETE":
        raise HTTPException(422, "Type DELETE exactly to confirm permanent account deletion.")
    if not verify_password(data.password, current_user.hashed_password):
        raise HTTPException(401, "The password is incorrect. Your account was not deleted.")

    user_id = current_user.id
    # Delete dependent rows explicitly so cleanup also works on SQLite development databases.
    dependent_models = [
        FollowUpTask,
        JobApplication,
        JobLead,
        DiscoveredJob,
        SavedJob,
        HRMessage,
        JobDiscoveryRun,
        AgentSettings,
        GmailConnection,
        ResumeDocument,
        CareerProfile,
        CandidateProfile,
    ]
    for model in dependent_models:
        db.query(model).filter(model.user_id == user_id).delete(synchronize_session=False)

    db.delete(current_user)
    db.commit()

    # Resume files are stored in a dedicated per-user directory; never unlink paths from DB values.
    user_folder = UPLOAD_DIR / f"user_{user_id}"
    if user_folder.exists() and user_folder.is_dir():
        for item in user_folder.iterdir():
            if item.is_file() or item.is_symlink():
                item.unlink(missing_ok=True)
        try:
            user_folder.rmdir()
        except OSError:
            pass

    return {
        "success": True,
        "message": "Your SR JobPilot account and workspace data have been permanently deleted.",
        "google_access_note": "If Gmail was connected, also remove SR JobPilot access from your Google Account security settings.",
    }
