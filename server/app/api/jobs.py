
from fastapi import APIRouter, Query

from app.services.jobs import discover_jobs

router = APIRouter(prefix="/api/jobs", tags=["Jobs"])

@router.get("/")
async def get_jobs(
    search: str = "",
    category: str = Query("all", pattern="^(all|cybersecurity|software)$"),
    location: str = "",
    remote: bool | None = None,
    skills: str = "",
    page: int = Query(1, ge=1, le=10),
):
    skill_list = [
        skill.strip()
        for skill in skills.split(",")
        if skill.strip()
    ]

    return await discover_jobs(
        search=search,
        category=category,
        location=location,
        remote=remote,
        skills=skill_list,
        page=page,
    )
