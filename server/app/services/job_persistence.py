from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.discovered_job import DiscoveredJob


def persist_discovered_jobs(db: Session, user_id: int, profile_id: int, jobs: list[dict]) -> int:
    now = datetime.now(timezone.utc)
    saved = 0
    for job in jobs:
        url = str(job.get("url") or "").strip()
        if not url:
            continue
        source = str(job.get("source") or "unknown")[:80]
        external_id = str(job.get("external_id") or job.get("id") or url)[:500]
        row = db.query(DiscoveredJob).filter_by(
            user_id=user_id, career_profile_id=profile_id, source=source, external_job_id=external_id
        ).first()
        values = {
            "title": str(job.get("title") or "Untitled role")[:300],
            "company": str(job.get("company") or "Company not listed")[:250],
            "location": str(job.get("location") or "")[:250],
            "remote": bool(job.get("remote")),
            "description": str(job.get("description") or "")[:12000],
            "tags": "\n".join(str(x) for x in (job.get("tags") or []) if x)[:5000],
            "job_types": "\n".join(str(x) for x in (job.get("job_types") or []) if x)[:1000],
            "url": url[:1500],
            "posted_at": str(job.get("posted_at") or "")[:80] or None,
            "match_score": int(job.get("match_score") or 0),
            "last_seen_at": now,
        }
        if row:
            for key, value in values.items():
                setattr(row, key, value)
        else:
            db.add(DiscoveredJob(
                user_id=user_id, career_profile_id=profile_id, source=source,
                external_job_id=external_id, first_seen_at=now, **values
            ))
        saved += 1
    return saved
