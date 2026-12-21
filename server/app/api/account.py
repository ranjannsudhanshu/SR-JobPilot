from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.saved_job import SavedJob
from app.models.user import CandidateProfile, User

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
