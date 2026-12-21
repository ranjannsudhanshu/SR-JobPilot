from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.user import User
from app.models.career_profile import CareerProfile
from app.models.resume import ResumeDocument
from app.models.saved_job import SavedJob
from app.models.automation import JobApplication, JobLead
from app.models.reporting import FollowUpTask

router = APIRouter(prefix="/api/admin", tags=["Administration"])


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return current_user


@router.get("/overview")
def overview(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    def count(model):
        return int(db.query(func.count(model.id)).scalar() or 0)
    active_users = db.query(func.count(User.id)).filter(User.is_active.is_(True)).scalar() or 0
    disabled_users = db.query(func.count(User.id)).filter(User.is_active.is_(False)).scalar() or 0
    return {
        "success": True,
        "metrics": {
            "users_total": count(User),
            "users_active": int(active_users),
            "users_disabled": int(disabled_users),
            "career_profiles": count(CareerProfile),
            "resumes": count(ResumeDocument),
            "saved_jobs": count(SavedJob),
            "applications": count(JobApplication),
            "job_leads": count(JobLead),
            "follow_ups": count(FollowUpTask),
        },
    }


@router.get("/users")
def list_users(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str = Query("", max_length=120),
):
    query = db.query(User)
    if search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(func.lower(User.email).like(term) | func.lower(User.full_name).like(term))
    total = query.count()
    rows = query.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "success": True,
        "page": page,
        "page_size": page_size,
        "total": total,
        "users": [{
            "id": row.id,
            "full_name": row.full_name,
            "email": row.email,
            "role": row.role,
            "is_active": row.is_active,
            "email_verified": row.email_verified,
            "created_at": row.created_at,
        } for row in rows],
    }


@router.patch("/users/{user_id}/status")
def update_user_status(
    user_id: int,
    payload: dict,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    active = payload.get("is_active")
    if not isinstance(active, bool):
        raise HTTPException(status_code=422, detail="is_active must be true or false.")
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == admin.id and not active:
        raise HTTPException(status_code=400, detail="You cannot disable your own administrator account.")
    if target.role == "admin":
        raise HTTPException(status_code=403, detail="Administrator accounts must be managed through the deployment allowlist.")
    target.is_active = active
    db.commit()
    return {"success": True, "user_id": target.id, "is_active": target.is_active}
