from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.resume import ResumeDocument
from app.models.reporting import JobDiscoveryRun
from app.models.user import CandidateProfile, User
from app.services.jobs import discover_jobs

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])


@router.get("/recommended")
async def get_recommended_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1, le=10),
):
    profile = db.query(CandidateProfile).filter_by(user_id=current_user.id).first()
    resume = (
        db.query(ResumeDocument)
        .filter_by(user_id=current_user.id)
        .order_by(ResumeDocument.uploaded_at.desc())
        .first()
    )
    skills_text = profile.skills if profile and profile.skills else ""
    if not skills_text and resume:
        skills_text = resume.extracted_text
    skills = [part.strip() for part in (skills_text or "").replace("\n", ",").split(",") if len(part.strip()) > 1]
    preferred_location = profile.preferred_location if profile else ""
    preferred_job_type = (profile.preferred_job_type or "").lower() if profile else ""
    remote = True if "remote" in preferred_job_type else None
    result = await discover_jobs(
        category="all",
        location=preferred_location or "",
        remote=remote,
        skills=skills[:40],
        page=page,
    )
    db.add(JobDiscoveryRun(user_id=current_user.id, source="multi_source", jobs_found=result.get("total", 0)))
    db.commit()
    result["personalized_for"] = current_user.id
    result["matching_basis"] = "candidate profile and latest uploaded resume" if resume or skills_text else "no resume/profile skills yet; upload a resume for personalized matching"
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
    return await discover_jobs(
        search=search,
        category=category,
        location=location,
        remote=remote,
        skills=skill_list,
        page=page,
    )
