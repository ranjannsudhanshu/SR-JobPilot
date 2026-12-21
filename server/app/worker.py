import asyncio
import base64
from email.mime.text import MIMEText

import httpx
import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import or_, update
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.core.config import settings
from app.models.agent_settings import AgentSettings
from app.models.automation import GmailConnection, JobApplication
from app.models.reporting import FollowUpTask, HRMessage, JobDiscoveryRun
from app.models.resume import ResumeDocument
from app.models.career_profile import CareerProfile
from app.models.user import CandidateProfile
from app.models.saved_job import SavedJob
from app.services.gmail_jobs import scan_gmail_hr_messages, scan_gmail_jobs
from app.services.jobs import discover_jobs
from app.services.job_persistence import persist_discovered_jobs
from app.services.skill_extraction import extract_skills

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("sr-jobpilot-worker")


SEARCH_LOCK_MINUTES = 45
SEARCH_RETRY_BASE_MINUTES = 15
SEARCH_RETRY_MAX_MINUTES = 360


def retry_delay(failure_count: int) -> timedelta:
    """Exponential retry delay capped at six hours."""
    failures = max(1, int(failure_count or 1))
    minutes = min(SEARCH_RETRY_BASE_MINUTES * (2 ** min(failures - 1, 8)), SEARCH_RETRY_MAX_MINUTES)
    return timedelta(minutes=minutes)


def is_retry_due(retry_after: datetime | None, now: datetime | None = None) -> bool:
    if retry_after is None:
        return True
    now = now or datetime.now(timezone.utc)
    if retry_after.tzinfo is None:
        retry_after = retry_after.replace(tzinfo=timezone.utc)
    return now >= retry_after


def _claim_search_slot(db: Session, user_id: int, now: datetime | None = None) -> bool:
    """Atomically claim a per-user lease so multiple worker instances do not overlap."""
    now = now or datetime.now(timezone.utc)
    result = db.query(AgentSettings).filter(
        AgentSettings.user_id == user_id,
        AgentSettings.background_search_enabled.is_(True),
        or_(AgentSettings.search_lock_until.is_(None), AgentSettings.search_lock_until <= now),
    ).update(
        {AgentSettings.search_lock_until: now + timedelta(minutes=SEARCH_LOCK_MINUTES)},
        synchronize_session=False,
    )
    db.commit()
    return result == 1


def _finish_search_attempt(db: Session, user_id: int, successful_profiles: int, now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    prefs = db.query(AgentSettings).filter_by(user_id=user_id).first()
    if not prefs:
        return
    if successful_profiles:
        prefs.search_failure_count = 0
        prefs.search_retry_after = None
    else:
        prefs.search_failure_count = int(prefs.search_failure_count or 0) + 1
        prefs.search_retry_after = now + retry_delay(prefs.search_failure_count)
    prefs.last_search_at = now
    prefs.search_lock_until = None
    db.commit()


def is_due(last_run: datetime | None, interval: timedelta) -> bool:
    if last_run is None:
        return True
    if last_run.tzinfo is None:
        last_run = last_run.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - last_run >= interval


async def send_daily_digest(db: Session, connection: GmailConnection, user_id: int):
    if not settings.gmail_client_id or not settings.gmail_client_secret:
        raise RuntimeError("Gmail OAuth client is not configured.")
    from app.services.gmail_jobs import decrypt_refresh_token

    async with httpx.AsyncClient(timeout=25) as client:
        token_response = await client.post("https://oauth2.googleapis.com/token", data={
            "client_id": settings.gmail_client_id,
            "client_secret": settings.gmail_client_secret,
            "refresh_token": decrypt_refresh_token(connection.refresh_token_encrypted),
            "grant_type": "refresh_token",
        })
        if token_response.is_error:
            raise RuntimeError("Gmail token refresh failed; reconnect Gmail.")
        access_token = token_response.json().get("access_token")
        if not access_token:
            raise RuntimeError("Google did not return an access token.")

        day_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        jobs_found = db.query(JobDiscoveryRun).filter(
            JobDiscoveryRun.user_id == user_id,
            JobDiscoveryRun.created_at >= day_start,
        ).with_entities(JobDiscoveryRun.jobs_found).all()
        submitted = db.query(JobApplication).filter(
            JobApplication.user_id == user_id,
            JobApplication.status.in_(["submitted", "applied"]),
        ).count()
        pending = db.query(JobApplication).filter(
            JobApplication.user_id == user_id,
            JobApplication.status.in_(["needs_review", "pending_review", "approved_to_apply"]),
        ).count()
        saved = db.query(SavedJob).filter_by(user_id=user_id).count()
        due = db.query(FollowUpTask).filter(
            FollowUpTask.user_id == user_id,
            FollowUpTask.status == "pending",
            FollowUpTask.due_at <= datetime.now(timezone.utc),
        ).count()
        hr_replies = db.query(HRMessage).filter(
            HRMessage.user_id == user_id,
            HRMessage.received_at >= day_start,
            HRMessage.category.in_(["hr_reply", "interview"]),
        ).count()

        body = (
            "Your SR JobPilot daily career digest\n\n"
            f"Jobs discovered today: {sum(int(row[0] or 0) for row in jobs_found)}\n"
            f"Applications recorded as submitted: {submitted}\n"
            f"Applications awaiting your action: {pending}\n"
            f"Saved jobs: {saved}\n"
            f"Follow-ups overdue: {due}\n"
            f"HR/interview messages detected today: {hr_replies}\n\n"
            "This is a summary only. SR JobPilot does not submit applications or send recruiter replies automatically."
        )
        message = MIMEText(body, "plain", "utf-8")
        message["To"] = connection.gmail_email
        message["From"] = connection.gmail_email
        message["Subject"] = "Your SR JobPilot daily career digest"
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii").rstrip("=")
        sent = await client.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": f"Bearer {access_token}"},
            json={"raw": raw},
        )
        if sent.status_code == 403:
            raise RuntimeError("Gmail send permission missing; disconnect and reconnect Gmail to approve gmail.send.")
        if sent.is_error:
            raise RuntimeError("Gmail daily digest could not be sent.")
        return sent.json()


def _process_career_profile(db: Session, user_id: int, profile: CareerProfile) -> tuple[int, int]:
    """Run and persist one profile's discovery inside the caller's transaction."""
    resume = (
        db.query(ResumeDocument)
        .filter_by(user_id=user_id, career_profile_id=profile.id)
        .order_by(ResumeDocument.uploaded_at.desc())
        .first()
    )
    # Keep both profile-entered skills and resume-derived skills in matching.
    skills_text = "\\n".join(
        part for part in (profile.skills or "", resume.extracted_text if resume else "")
        if part.strip()
    )
    skills = extract_skills(skills_text, limit=60)
    result = asyncio.run(discover_jobs(
        search=(profile.preferred_roles or "").replace("\\n", " ").strip(),
        category="all",
        location=profile.preferred_location or "",
        remote=True if (profile.work_mode or "").lower() == "remote" or "remote" in (profile.preferred_job_type or "").lower() else None,
        skills=skills[:40],
    ))
    found = result.get("total", len(result.get("jobs", [])))
    persisted = persist_discovered_jobs(db, user_id, profile.id, result.get("jobs", []))
    db.add(JobDiscoveryRun(user_id=user_id, source=f"cloud_profile_{profile.id}", jobs_found=found))
    return found, persisted


def _run_profiles_independently(
    db: Session,
    user_id: int,
    profiles: list[CareerProfile],
    processor=None,
) -> tuple[int, int]:
    """Commit each profile separately so one provider/profile failure cannot erase others."""
    process = processor or _process_career_profile
    successful = 0
    total_found = 0
    for profile in profiles:
        try:
            # A savepoint protects the current profile; the commit makes earlier
            # successful profiles durable before moving to the next one.
            with db.begin_nested():
                found, persisted = process(db, user_id, profile)
            db.commit()
            successful += 1
            total_found += found
            logger.info(
                "Background search completed for user_id=%s profile_id=%s; jobs=%s stored=%s",
                user_id, profile.id, found, persisted,
            )
        except Exception:
            db.rollback()
            logger.exception(
                "Background search failed for user_id=%s profile_id=%s; continuing with remaining profiles",
                user_id, profile.id,
            )
    return successful, total_found


def run_agent_cycle():
    db: Session = SessionLocal()
    try:
        rows = db.query(AgentSettings).all()
        logger.info("Starting cloud agent cycle for %s configured users", len(rows))
        for prefs in rows:
            user_id = prefs.user_id
            has_failures = int(prefs.search_failure_count or 0) > 0
            regular_search_due = is_due(
                prefs.last_search_at, timedelta(hours=prefs.search_interval_hours or 6)
            )
            retry_search_due = has_failures and is_retry_due(prefs.search_retry_after)
            search_due = prefs.background_search_enabled and (
                retry_search_due or (not has_failures and regular_search_due)
            )
            if search_due and _claim_search_slot(db, user_id):
                try:
                    profiles = db.query(CareerProfile).filter_by(user_id=user_id).all()
                    if not profiles:
                        legacy = db.query(CandidateProfile).filter_by(user_id=user_id).first()
                        fallback = CareerProfile(user_id=user_id, profile_name="Primary Career Profile", is_default=True)
                        if legacy:
                            for field in ("headline", "education", "skills", "experience", "projects", "preferred_location", "preferred_job_type"):
                                setattr(fallback, field, getattr(legacy, field, None))
                        db.add(fallback)
                        db.flush()
                        db.query(ResumeDocument).filter_by(user_id=user_id, career_profile_id=None).update({"career_profile_id": fallback.id})
                        db.commit()
                        profiles = db.query(CareerProfile).filter_by(user_id=user_id).all()

                    successful, total_found = _run_profiles_independently(db, user_id, profiles)
                    _finish_search_attempt(db, user_id, successful)
                    logger.info(
                        "Background searches finished for user_id=%s; profiles_succeeded=%s/%s jobs=%s",
                        user_id, successful, len(profiles), total_found,
                    )
                except Exception:
                    db.rollback()
                    _finish_search_attempt(db, user_id, 0)
                    logger.exception("Background search cycle failed for user_id=%s", user_id)

            if prefs.daily_digest_email_enabled and is_due(prefs.last_daily_digest_at, timedelta(hours=24)):
                connection = db.query(GmailConnection).filter_by(user_id=user_id).first()
                if connection:
                    try:
                        result = asyncio.run(send_daily_digest(db, connection, user_id))
                        prefs.last_daily_digest_at = datetime.now(timezone.utc)
                        db.commit()
                        logger.info("Daily digest sent for user_id=%s message_id=%s", user_id, result.get("id"))
                    except Exception:
                        db.rollback()
                        retry_row = db.query(AgentSettings).filter_by(user_id=user_id).first()
                        if retry_row:
                            retry_row.last_daily_digest_at = datetime.now(timezone.utc)
                            db.commit()
                        logger.exception("Daily digest failed for user_id=%s; next attempt is due in 24 hours", user_id)

            if prefs.gmail_monitor_enabled and is_due(prefs.last_gmail_scan_at, timedelta(hours=1)):
                connection = db.query(GmailConnection).filter_by(user_id=user_id).first()
                if connection:
                    try:
                        asyncio.run(scan_gmail_jobs(db, connection, user_id))
                        asyncio.run(scan_gmail_hr_messages(db, connection, user_id))
                        prefs.last_gmail_scan_at = datetime.now(timezone.utc)
                        db.commit()
                        logger.info("Gmail monitoring completed for user_id=%s", user_id)
                    except Exception:
                        db.rollback()
                        logger.exception("Gmail monitoring failed for user_id=%s", user_id)
    finally:
        db.close()


def main():
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(run_agent_cycle, "interval", minutes=15, id="per_user_agent_cycle", max_instances=1, coalesce=True)
    logger.info("SR JobPilot cloud worker started; cycle interval=15 minutes")
    run_agent_cycle()
    scheduler.start()


if __name__ == "__main__":
    main()
