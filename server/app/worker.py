import asyncio
import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models.agent_settings import AgentSettings
from app.models.automation import GmailConnection
from app.models.reporting import JobDiscoveryRun
from app.models.resume import ResumeDocument
from app.models.user import CandidateProfile
from app.services.gmail_jobs import scan_gmail_hr_messages, scan_gmail_jobs
from app.services.jobs import discover_jobs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("sr-jobpilot-worker")


def is_due(last_run: datetime | None, interval: timedelta) -> bool:
    if last_run is None:
        return True
    if last_run.tzinfo is None:
        last_run = last_run.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - last_run >= interval


def run_agent_cycle():
    db: Session = SessionLocal()
    try:
        rows = db.query(AgentSettings).all()
        logger.info("Starting cloud agent cycle for %s configured users", len(rows))
        for prefs in rows:
            user_id = prefs.user_id
            if prefs.background_search_enabled and is_due(
                prefs.last_search_at, timedelta(hours=prefs.search_interval_hours or 6)
            ):
                try:
                    profile = db.query(CandidateProfile).filter_by(user_id=user_id).first()
                    resume = db.query(ResumeDocument).filter_by(user_id=user_id).order_by(ResumeDocument.uploaded_at.desc()).first()
                    skills_text = (profile.skills if profile and profile.skills else "") or (resume.extracted_text if resume else "")
                    skills = [x.strip() for x in skills_text.replace("\n", ",").split(",") if len(x.strip()) > 1]
                    result = asyncio.run(discover_jobs(
                        category="all",
                        location=profile.preferred_location if profile and profile.preferred_location else "",
                        remote=True if profile and "remote" in (profile.preferred_job_type or "").lower() else None,
                        skills=skills[:40],
                    ))
                    db.add(JobDiscoveryRun(user_id=user_id, source="cloud_multi_source", jobs_found=result.get("total", len(result.get("jobs", [])))))
                    prefs.last_search_at = datetime.now(timezone.utc)
                    db.commit()
                    logger.info("Background search completed for user_id=%s; jobs=%s", user_id, result.get("total", 0))
                except Exception:
                    db.rollback()
                    logger.exception("Background search failed for user_id=%s", user_id)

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
