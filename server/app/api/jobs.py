from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.career_profile import CareerProfile
from app.models.resume import ResumeDocument
from app.models.reporting import JobDiscoveryRun
from app.models.user import User
from app.services.jobs import discover_jobs

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


@router.get("/recommended")
async def get_recommended_jobs(
    profile_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1, le=10),
):
    query = db.query(CareerProfile).filter_by(user_id=current_user.id)
    profile = query.filter_by(id=profile_id).first() if profile_id else query.order_by(CareerProfile.is_default.desc(), CareerProfile.id.asc()).first()
    if profile_id and not profile:
        raise HTTPException(404, "Career profile not found.")
    if not profile:
        profile = CareerProfile(user_id=current_user.id, profile_name="Primary Career Profile", is_default=True)
        db.add(profile)
        db.commit()
        db.refresh(profile)

    resume = (
        db.query(ResumeDocument)
        .filter_by(user_id=current_user.id, career_profile_id=profile.id)
        .order_by(ResumeDocument.uploaded_at.desc())
        .first()
    )
    skills_text = profile.skills or (resume.extracted_text if resume else "")
    skills = [part.strip() for part in (skills_text or "").replace("\n", ",").split(",") if len(part.strip()) > 1]
    preferred_location = profile.preferred_location or ""
    preferred_job_type = (profile.preferred_job_type or "").lower()
    remote = True if "remote" in preferred_job_type or (profile.work_mode or "").lower() == "remote" else None
    role_query = (profile.preferred_roles or "").replace("\n", " ").strip()
    result = await discover_jobs(
        search=role_query,
        category="all",
        location=preferred_location,
        remote=remote,
        skills=skills[:40],
        page=page,
    )
    db.add(JobDiscoveryRun(user_id=current_user.id, source="profile_personalized_multi_source", jobs_found=result.get("total", 0)))
    db.commit()
    result["profile"] = {"id": profile.id, "name": profile.profile_name}
    result["matching_basis"] = "selected career profile and its linked resume" if resume or skills_text else "profile preferences only; add skills or link a resume for stronger matching"
    return result


@router.get("/")
async def get_jobs(
    search: str = "",
    category: str = Query("all", pattern="^(all|cybersecurity|software)$"),
    location: str = "",
    remote: bool | None = None,
    skills: str = "",
    page: int = Query(1, ge=1, le=10),
):
    skill_list = [skill.strip() for skill in skills.split(",") if skill.strip()]
    return await discover_jobs(search=search, category=category, location=location, remote=remote, skills=skill_list, page=page)
