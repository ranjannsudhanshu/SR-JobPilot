import asyncio
import html
import re
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import HTTPException

from app.core.config import settings

PROVIDERS = {
    "Arbeitnow": "https://www.arbeitnow.com/api/job-board-api",
    "Remotive": "https://remotive.com/api/remote-jobs",
    "RemoteOK": "https://remoteok.com/api",
}

CYBER_KEYWORDS = [
    "cybersecurity", "cyber security", "soc analyst", "security analyst",
    "network security", "information security", "penetration testing",
    "penetration tester", "siem", "security engineer", "vulnerability",
    "threat intelligence", "security intern",
]
SOFTWARE_KEYWORDS = [
    "software developer", "software engineer", "python developer",
    "backend developer", "frontend developer", "full stack", "web developer",
    "developer intern", "software intern",
]


def clean_html(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


ENTRY_LEVEL_TERMS = ("intern", "internship", "fresher", "graduate", "entry level", "entry-level", "trainee", "junior", "early career")
SENIOR_TERMS = ("senior", "staff engineer", "principal", "lead engineer", "10+ years", "8+ years")


def _role_tokens(search: str) -> list[str]:
    phrases = [part.strip().lower() for part in re.split(r"[,;|\\n]+", search) if part.strip()]
    tokens = []
    for phrase in phrases:
        tokens.extend(re.findall(r"[a-z0-9+#.]+", phrase))
    ignored = {"and", "or", "the", "for", "with", "role", "job", "developer", "engineer", "internship", "intern"}
    return list(dict.fromkeys(token for token in tokens if len(token) > 2 and token not in ignored))


def calculate_match(job: dict, skills: list[str], role_tokens: list[str] | None = None) -> int:
    content = " ".join([
        job.get("title", ""), job.get("description", ""),
        " ".join(job.get("tags", [])), " ".join(job.get("job_types", [])),
    ]).lower()
    normalized = list(dict.fromkeys(x.lower().strip() for x in skills if x.strip()))
    role_tokens = role_tokens or []
    matched_skills = [skill for skill in normalized if skill in content]
    matched_roles = [term for term in role_tokens if term in content]
    skill_score = (len(matched_skills) / max(1, len(normalized))) * 60 if normalized else 0
    role_score = (len(matched_roles) / max(1, len(role_tokens))) * 25 if role_tokens else 0
    entry_intent = any(term in " ".join(role_tokens) for term in ("intern", "fresher", "graduate", "trainee", "junior"))
    entry_text = (job.get("title", "") + " " + job.get("description", "") + " " + " ".join(job.get("job_types", []))).lower()
    entry_fit = 15 if entry_intent and any(term in entry_text for term in ENTRY_LEVEL_TERMS) else 0
    if entry_intent and any(term in entry_text for term in SENIOR_TERMS):
        entry_fit = -15
    score = skill_score + role_score + entry_fit
    return max(0, min(100, round(score)))


def matches_category(job: dict, category: str) -> bool:
    if category == "all":
        return True
    content = " ".join([job.get("title", ""), job.get("description", ""), " ".join(job.get("tags", []))]).lower()
    words = CYBER_KEYWORDS if category == "cybersecurity" else SOFTWARE_KEYWORDS
    return any(word in content for word in words)


def _timestamp(value: Any) -> str | None:
    if not value:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc).isoformat()
        return str(value)
    except (ValueError, TypeError, OSError):
        return None


def _normalize(item: dict, source: str) -> dict | None:
    if source == "Arbeitnow":
        title, company = item.get("title"), item.get("company_name")
        url, location = item.get("url"), item.get("location") or ""
        description, tags = item.get("description", ""), item.get("tags") or []
        remote = bool(item.get("remote"))
        posted = _timestamp(item.get("created_at"))
        external_id = item.get("slug") or url
        types = item.get("job_types") or []
    elif source == "Remotive":
        title, company = item.get("title"), item.get("company_name")
        url, location = item.get("url"), item.get("candidate_required_location") or "Remote"
        description, tags = item.get("description", ""), item.get("tags") or []
        remote, posted = True, _timestamp(item.get("publication_date"))
        external_id, types = str(item.get("id") or url), [item.get("job_type")] if item.get("job_type") else []
    elif source.startswith("Greenhouse:"):
        title, company = item.get("title"), item.get("company_name") or source.split(":", 1)[1]
        url = item.get("absolute_url")
        location = ((item.get("location") or {}).get("name") or "Not specified")
        description = item.get("content", "")
        departments = item.get("departments") or []
        tags = [str(x.get("name")) for x in departments if isinstance(x, dict) and x.get("name")]
        remote = "remote" in location.lower()
        posted = _timestamp(item.get("updated_at"))
        external_id, types = str(item.get("id") or url), []
    elif source.startswith("Lever:"):
        categories = item.get("categories") or {}
        title, company = item.get("text"), item.get("company") or source.split(":", 1)[1]
        url = item.get("hostedUrl") or item.get("applyUrl")
        location = categories.get("location") or "Not specified"
        description = item.get("descriptionPlain") or item.get("description") or ""
        tags = [str(categories.get(k)) for k in ("team", "department", "commitment") if categories.get(k)]
        remote = "remote" in location.lower()
        posted = _timestamp((item.get("createdAt") or 0) / 1000) if item.get("createdAt") else None
        external_id, types = str(item.get("id") or url), [str(categories.get("commitment"))] if categories.get("commitment") else []
    else:
        title, company = item.get("position"), item.get("company")
        url, location = item.get("url"), item.get("location") or "Remote"
        description, tags = item.get("description", ""), item.get("tags") or []
        remote, posted = True, _timestamp(item.get("date"))
        external_id, types = str(item.get("id") or url), []

    if not title or not url:
        return None
    return {
        "id": f"{source.lower()}:{external_id}",
        "external_id": str(external_id),
        "title": str(title).strip(),
        "company": str(company or "Company not listed").strip(),
        "location": str(location or "Not specified").strip(),
        "remote": remote,
        "description": clean_html(description)[:2400],
        "tags": [str(x) for x in tags if x],
        "job_types": types,
        "url": str(url),
        "source": source,
        "posted_at": posted,
    }


async def _fetch_provider(client: httpx.AsyncClient, source: str, page: int) -> list[dict]:
    if source.startswith("Greenhouse:"):
        board = source.split(":", 1)[1]
        url, params = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", {"content": "true"}
    elif source.startswith("Lever:"):
        site = source.split(":", 1)[1]
        url, params = f"https://api.lever.co/v0/postings/{site}", {"mode": "json"}
    else:
        url = PROVIDERS[source]
        params = {"page": page} if source == "Arbeitnow" else ({"limit": 100} if source == "Remotive" else None)
    headers = {"Accept": "application/json", "User-Agent": "SR-JobPilot/1.0 (job discovery)"}
    response = await client.get(url, params=params, headers=headers)
    response.raise_for_status()
    payload = response.json()
    if source == "Arbeitnow":
        items = payload.get("data", [])
    elif source == "Remotive":
        items = payload.get("jobs", [])
    elif source.startswith("Greenhouse:"):
        items = payload.get("jobs", [])
    elif source.startswith("Lever:"):
        items = payload if isinstance(payload, list) else []
    else:
        items = payload[1:] if isinstance(payload, list) else []
    return [job for item in items if isinstance(item, dict) if (job := _normalize(item, source))]


async def discover_jobs(
    search: str = "",
    category: str = "all",
    location: str = "",
    remote: bool | None = None,
    skills: list[str] | None = None,
    page: int = 1,
):
    skills = skills or []
    provider_urls = dict(PROVIDERS)
    for board in (settings.greenhouse_boards or "").split(","):
        slug = board.strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{2,80}", slug):
            provider_urls[f"Greenhouse:{slug}"] = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
    for site in (settings.lever_sites or "").split(","):
        slug = site.strip()
        if re.fullmatch(r"[A-Za-z0-9_-]{2,80}", slug):
            provider_urls[f"Lever:{slug}"] = f"https://api.lever.co/v0/postings/{slug}"

    async with httpx.AsyncClient(timeout=18, follow_redirects=True) as client:
        results = await asyncio.gather(
            *[_fetch_provider(client, name, page) for name in provider_urls],
            return_exceptions=True,
        )

    jobs: list[dict] = []
    provider_status = {}
    for source, result in zip(provider_urls, results):
        if isinstance(result, Exception):
            provider_status[source] = "temporarily_unavailable"
            continue
        provider_status[source] = "available"
        jobs.extend(result)

    if not jobs:
        raise HTTPException(502, "All job providers are temporarily unavailable. Please try again later.")

    unique: dict[str, dict] = {}
    for job in jobs:
        key = re.sub(r"[^a-z0-9]", "", (job["title"] + job["company"]).lower())
        unique.setdefault(key or job["id"], job)

    filtered = []
    search_terms = [term.strip().lower() for term in re.split(r"[,;|\n]+", search) if term.strip()]
    for job in unique.values():
        searchable = " ".join([job["title"], job["company"], job["location"], job["description"], " ".join(job["tags"])]).lower()
        if search_terms and not any(term in searchable for term in search_terms):
            continue
        if location and location.lower() not in job["location"].lower():
            continue
        if remote is not None and job["remote"] != remote:
            continue
        if not matches_category(job, category):
            continue
        job["match_score"] = calculate_match(job, skills)
        filtered.append(job)

    filtered.sort(key=lambda item: (item["match_score"], item["posted_at"] or ""), reverse=True)
    return {
        "success": True,
        "total": len(filtered),
        "page": page,
        "source": "Multi-source",
        "providers": provider_status,
        "coverage_note": "Jobs are aggregated from public provider feeds. Availability and geographic coverage vary by provider; always verify the employer's original listing.",
        "jobs": filtered,
    }
