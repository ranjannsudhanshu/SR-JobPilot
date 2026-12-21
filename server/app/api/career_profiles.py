from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.career_profile import CareerProfile
from app.models.resume import ResumeDocument
from app.models.user import User, CandidateProfile

router = APIRouter(prefix="/api/career-profiles", tags=["Career Profiles"])

EDITABLE = {
    "profile_name", "contact_name", "contact_email", "contact_phone", "headline", "summary", "education", "skills", "experience",
    "projects", "certifications", "achievements", "languages", "professional_links",
    "preferred_roles", "preferred_location", "preferred_job_type", "work_mode",
    "salary_min", "salary_max",
}


def serialize(profile: CareerProfile):
    return {key: getattr(profile, key) for key in (
        "id", "user_id", "profile_name", "contact_name", "contact_email", "contact_phone", "headline", "summary", "education", "skills",
        "experience", "projects", "certifications", "achievements", "languages",
        "professional_links", "preferred_roles", "preferred_location", "preferred_job_type",
        "work_mode", "salary_min", "salary_max", "is_default", "created_at", "updated_at"
    )}


def owned_profile(db: Session, user_id: int, profile_id: int):
    profile = db.query(CareerProfile).filter_by(id=profile_id, user_id=user_id).first()
    if not profile:
        raise HTTPException(404, "Career profile not found.")
    return profile


def ensure_default_profile(db: Session, user: User):
    profile = db.query(CareerProfile).filter_by(user_id=user.id).order_by(CareerProfile.is_default.desc(), CareerProfile.id.asc()).first()
    if profile:
        return profile
    profile = CareerProfile(user_id=user.id, profile_name="Primary Career Profile", is_default=True)
    legacy = db.query(CandidateProfile).filter_by(user_id=user.id).first()
    if legacy:
        for field in ("headline", "education", "skills", "experience", "projects", "preferred_location", "preferred_job_type"):
            setattr(profile, field, getattr(legacy, field, None))
    db.add(profile)
    db.flush()
    # Preserve existing resumes and associate unlinked documents with the migrated primary profile.
    db.query(ResumeDocument).filter_by(user_id=user.id, career_profile_id=None).update({"career_profile_id": profile.id})
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/")
def list_profiles(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(CareerProfile).filter_by(user_id=current_user.id).order_by(CareerProfile.is_default.desc(), CareerProfile.created_at.asc()).all()
    if not rows:
        rows = [ensure_default_profile(db, current_user)]
    else:
        db.query(ResumeDocument).filter_by(user_id=current_user.id, career_profile_id=None).update({"career_profile_id": rows[0].id})
        db.commit()
    return {"success": True, "profiles": [serialize(row) for row in rows]}


@router.post("/", status_code=201)
def create_profile(payload: dict, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    name = str(payload.get("profile_name") or "").strip()
    if not name or len(name) > 120:
        raise HTTPException(422, "Profile name is required (maximum 120 characters).")
    if db.query(CareerProfile).filter_by(user_id=current_user.id, profile_name=name).first():
        raise HTTPException(409, "A profile with this name already exists.")
    existing = db.query(CareerProfile).filter_by(user_id=current_user.id).count()
    if existing >= 4:
        raise HTTPException(409, "You can create up to four career profiles, matching the four resume slots.")
    profile = CareerProfile(user_id=current_user.id, profile_name=name, is_default=(existing == 0))
    for key in EDITABLE - {"profile_name"}:
        if key in payload:
            setattr(profile, key, payload[key])
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return {"success": True, "profile": serialize(profile)}


@router.get("/{profile_id}")
def get_profile(profile_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"success": True, "profile": serialize(owned_profile(db, current_user.id, profile_id))}


@router.put("/{profile_id}")
def update_profile(profile_id: int, payload: dict, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = owned_profile(db, current_user.id, profile_id)
    if "profile_name" in payload:
        name = str(payload.get("profile_name") or "").strip()
        if not name or len(name) > 120:
            raise HTTPException(422, "Profile name is required (maximum 120 characters).")
        duplicate = db.query(CareerProfile).filter(CareerProfile.user_id == current_user.id, CareerProfile.profile_name == name, CareerProfile.id != profile_id).first()
        if duplicate:
            raise HTTPException(409, "A profile with this name already exists.")
    for key, value in payload.items():
        if key in EDITABLE:
            setattr(profile, key, value)
    if profile.salary_min is not None and profile.salary_max is not None and profile.salary_min > profile.salary_max:
        raise HTTPException(422, "Minimum salary cannot be greater than maximum salary.")
    db.commit()
    db.refresh(profile)
    return {"success": True, "profile": serialize(profile)}


@router.post("/{profile_id}/make-default")
def make_default(profile_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = owned_profile(db, current_user.id, profile_id)
    db.query(CareerProfile).filter_by(user_id=current_user.id).update({"is_default": False})
    profile.is_default = True
    db.commit()
    return {"success": True, "profile": serialize(profile)}


@router.delete("/{profile_id}")
def delete_profile(profile_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = owned_profile(db, current_user.id, profile_id)
    remaining = db.query(CareerProfile).filter(CareerProfile.user_id == current_user.id, CareerProfile.id != profile_id).order_by(CareerProfile.created_at.asc()).all()
    if not remaining:
        raise HTTPException(409, "Keep at least one career profile. Create another profile before deleting this one.")
    db.query(ResumeDocument).filter_by(user_id=current_user.id, career_profile_id=profile_id).update({"career_profile_id": None})
    from app.models.automation import JobApplication
    db.query(JobApplication).filter_by(user_id=current_user.id, career_profile_id=profile_id).update({"career_profile_id": None})
    db.delete(profile)
    if profile.is_default:
        remaining[0].is_default = True
    db.commit()
    return {"success": True, "message": "Career profile deleted. Linked resumes and applications are retained."}
