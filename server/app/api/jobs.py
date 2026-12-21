from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.career_profile import CareerProfile
from app.models.resume import ResumeDocument
from app.models.reporting import JobDiscoveryRun
from app.models.user import User
from app.models.discovered_job import DiscoveredJob
from app.services.job_persistence import persist_discovered_jobs
from app.services.jobs import discover_jobs
from app.services.skill_extraction import extract_skills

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
    # Combine manually entered profile skills with the linked resume so neither source hides the other.
    skills_text = "\n".join(part for part in (profile.skills or "", resume.extracted_text if resume else "") if part.strip())
    skills = extract_skills(skills_text, limit=60)
    preferred_location = profile.preferred_location or ""
    preferred_job_type = (profile.preferred_job_type or "").lower()
    remote = True if "remote" in preferred_job_type or (profile.work_mode or "").lower() == "remote" else None
    role_query = (profile.preferred_roles or "").replace("\n", " ").strip()
    try:
        result = await discover_jobs(
            search=role_query,
            category="all",
            location=preferred_location,
            remote=remote,
            skills=skills[:40],
            page=page,
        )
        stored_count = persist_discovered_jobs(db, current_user.id, profile.id, result.get("jobs", []))
        db.add(JobDiscoveryRun(user_id=current_user.id, source="profile_personalized_multi_source", jobs_found=result.get("total", 0)))
        db.commit()
    except HTTPException:
        db.rollback()
        result = {"success": True, "total": 0, "page": page, "source": "Saved agent discoveries", "providers": {"live_feeds": "temporarily_unavailable"}, "jobs": []}
        stored_count = 0

    cached_rows = db.query(DiscoveredJob).filter_by(user_id=current_user.id, career_profile_id=profile.id).order_by(DiscoveredJob.last_seen_at.desc()).limit(200).all()
    merged = {str(job.get("url")): job for job in result.get("jobs", []) if job.get("url")}
    for row in cached_rows:
        merged.setdefault(row.url, {
            "id": str(row.id), "external_id": row.external_job_id, "title": row.title,
            "company": row.company, "location": row.location, "remote": row.remote,
            "description": row.description, "tags": [v for v in row.tags.splitlines() if v],
            "job_types": [v for v in row.job_types.splitlines() if v], "url": row.url,
            "source": row.source, "posted_at": row.posted_at, "match_score": row.match_score,
            "agent_discovered": True,
        })
    result["jobs"] = list(merged.values())
    result["total"] = len(result["jobs"])
    result["stored_for_profile"] = stored_count
    result["profile"] = {"id": profile.id, "name": profile.profile_name}
    result["matching_basis"] = "selected career profile and its linked resume" if resume or skills_text else "profile preferences only; add skills or link a resume for stronger matching"
    return result


@router.get("/discovered")
def list_agent_discoveries(profile_id: int | None = Query(None), current_user: User = Depends(get_current_user), db: Session = Depends(get_db), page: int = Query(1, ge=1, le=50)):
    query = db.query(DiscoveredJob).filter_by(user_id=current_user.id)
    if profile_id is not None:
        owned = db.query(CareerProfile).filter_by(id=profile_id, user_id=current_user.id).first()
        if not owned:
            raise HTTPException(404, "Career profile not found.")
        query = query.filter_by(career_profile_id=profile_id)
    rows = query.order_by(DiscoveredJob.last_seen_at.desc()).offset((page - 1) * 50).limit(50).all()
    return {"success": True, "jobs": [{"id": str(x.id), "external_id": x.external_job_id, "title": x.title, "company": x.company, "location": x.location, "remote": x.remote, "description": x.description, "tags": [v for v in x.tags.splitlines() if v], "job_types": [v for v in x.job_types.splitlines() if v], "url": x.url, "source": x.source, "posted_at": x.posted_at, "match_score": x.match_score, "profile_id": x.career_profile_id, "first_seen_at": x.first_seen_at, "last_seen_at": x.last_seen_at} for x in rows]}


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
