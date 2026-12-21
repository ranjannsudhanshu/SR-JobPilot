
import re
import html
from datetime import datetime, timezone

import httpx
from fastapi import HTTPException

JOB_API_URL = "https://www.arbeitnow.com/api/job-board-api"

CYBER_KEYWORDS = [
    "cybersecurity", "cyber security", "soc analyst",
    "security analyst", "network security", "information security",
    "penetration testing", "penetration tester", "siem",
    "security engineer", "vulnerability", "threat intelligence",
]

SOFTWARE_KEYWORDS = [
    "software developer", "software engineer", "python developer",
    "backend developer", "frontend developer", "full stack",
    "web developer", "developer intern",
]

def clean_html(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()

def calculate_match(job: dict, skills: list[str]) -> int:
    if not skills:
        return 0

    content = " ".join([
        job.get("title", ""),
        job.get("description", ""),
        " ".join(job.get("tags", [])),
    ]).lower()

    matched = sum(
        1 for skill in skills
        if skill.lower().strip() in content
    )

    return min(100, round((matched / len(skills)) * 100))

def matches_category(job: dict, category: str) -> bool:
    if category == "all":
        return True

    content = " ".join([
        job.get("title", ""),
        job.get("description", ""),
        " ".join(job.get("tags", [])),
    ]).lower()

    if category == "cybersecurity":
        return any(word in content for word in CYBER_KEYWORDS)

    if category == "software":
        return any(word in content for word in SOFTWARE_KEYWORDS)

    return True

async def discover_jobs(
    search: str = "",
    category: str = "all",
    location: str = "",
    remote: bool | None = None,
    skills: list[str] | None = None,
    page: int = 1,
):
    skills = skills or []

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                JOB_API_URL,
                params={"page": page},
                headers={"Accept": "application/json"},
            )
            response.raise_for_status()
            payload = response.json()

    except (httpx.HTTPError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="Job provider is temporarily unavailable. Please try again."
        )

    jobs = []

    for item in payload.get("data", []):
        title = item.get("title") or ""
        company = item.get("company_name") or ""
        job_location = item.get("location") or ""
        description = clean_html(item.get("description", ""))
        tags = item.get("tags") or []
        is_remote = bool(item.get("remote", False))

        job = {
            "id": item.get("slug") or item.get("url"),
            "title": title,
            "company": company,
            "location": job_location or ("Remote" if is_remote else "Not specified"),
            "remote": is_remote,
            "description": description[:1800],
            "tags": tags,
            "job_types": item.get("job_types") or [],
            "url": item.get("url"),
            "source": "Arbeitnow",
            "posted_at": (
                datetime.fromtimestamp(
                    item["created_at"], tz=timezone.utc
                ).isoformat()
                if item.get("created_at") else None
            ),
        }

        searchable = (
            title + " " + company + " " +
            job_location + " " + description + " " +
            " ".join(tags)
        ).lower()

        if search and search.lower() not in searchable:
            continue

        if location and location.lower() not in job_location.lower():
            continue

        if remote is not None and is_remote != remote:
            continue

        if not matches_category(job, category):
            continue

        job["match_score"] = calculate_match(job, skills)
        jobs.append(job)

    jobs.sort(
        key=lambda job: (
            job["match_score"],
            job["posted_at"] or ""
        ),
        reverse=True,
    )

    return {
        "success": True,
        "total": len(jobs),
        "page": page,
        "source": "Arbeitnow",
        "source_url": "https://www.arbeitnow.com/",
        "coverage_note": "This feed primarily covers Germany, Europe and remote roles. It is not an India-focused job feed.",
        "jobs": jobs,
    }
