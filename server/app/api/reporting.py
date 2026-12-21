from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.automation import JobApplication
from app.models.reporting import FollowUpTask, HRMessage, JobDiscoveryRun
from app.models.user import User

router = APIRouter(prefix="/api/reports", tags=["Daily reports and follow-ups"])


def utc_day_bounds():
    now = datetime.now(timezone.utc)
    start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    return start, start + timedelta(days=1)


@router.get("/daily")
def daily_report(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    start, end = utc_day_bounds()
    base_apps = db.query(JobApplication).filter(JobApplication.user_id == current_user.id)
    discovered = db.query(JobDiscoveryRun).filter(
        JobDiscoveryRun.user_id == current_user.id,
        JobDiscoveryRun.created_at >= start,
        JobDiscoveryRun.created_at < end,
    )
    replies = db.query(HRMessage).filter(
        HRMessage.user_id == current_user.id,
        HRMessage.received_at >= start,
        HRMessage.received_at < end,
        HRMessage.category == "hr_reply",
    )
    interviews = db.query(HRMessage).filter(
        HRMessage.user_id == current_user.id,
        HRMessage.received_at >= start,
        HRMessage.received_at < end,
        HRMessage.category == "interview",
    )
    followups = db.query(FollowUpTask).filter(
        FollowUpTask.user_id == current_user.id,
        FollowUpTask.status == "pending",
        FollowUpTask.due_at <= datetime.now(timezone.utc),
    )
    return {
        "success": True,
        "date": start.date().isoformat(),
        "timezone": "UTC",
        "metrics": {
            "jobs_discovered": sum(x.jobs_found for x in discovered.all()),
            "applications_submitted": base_apps.filter(JobApplication.status.in_(["submitted", "applied"]), JobApplication.updated_at >= start, JobApplication.updated_at < end).count(),
            "pending_approval": base_apps.filter(JobApplication.status.in_(["needs_review", "pending_review"])).count(),
            "hr_replies": replies.count(),
            "interviews": interviews.count(),
            "follow_ups_due": followups.count(),
        },
        "notes": ["Jobs discovered are counted when the authenticated discovery endpoint is used.", "Applications are counted as submitted only after a confirmed submission status is recorded.", "HR reply and interview counts are based on classified Gmail messages."],
    }


class FollowUpCreate(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    due_at: datetime
    application_id: int | None = None


@router.get("/follow-ups")
def list_followups(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(FollowUpTask).filter_by(user_id=current_user.id).order_by(FollowUpTask.due_at.asc()).limit(200).all()
    app_ids = [x.application_id for x in rows if x.application_id is not None]\n    applications = {x.id: x for x in db.query(JobApplication).filter(JobApplication.user_id == current_user.id, JobApplication.id.in_(app_ids)).all()} if app_ids else {}\n    return {"success": True, "follow_ups": [{"id": x.id, "title": x.title, "application_id": x.application_id, "application_label": (applications[x.application_id].company + " — " + applications[x.application_id].job_title) if x.application_id in applications else None, "due_at": x.due_at, "status": x.status} for x in rows]}


@router.post("/follow-ups", status_code=201)
def create_followup(data: FollowUpCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if data.application_id is not None:
        app = db.query(JobApplication).filter_by(id=data.application_id, user_id=current_user.id).first()
        if not app:
            raise HTTPException(404, "Application not found.")
    due_at = data.due_at
    if due_at.tzinfo is None:
        raise HTTPException(400, "due_at must include a timezone.")
    task = FollowUpTask(user_id=current_user.id, application_id=data.application_id, title=data.title, due_at=due_at)
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"success": True, "follow_up": {"id": task.id, "title": task.title, "due_at": task.due_at, "status": task.status}}


@router.patch("/follow-ups/{task_id}/complete")
def complete_followup(task_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    task = db.query(FollowUpTask).filter_by(id=task_id, user_id=current_user.id).first()
    if not task:
        raise HTTPException(404, "Follow-up task not found.")
    task.status = "completed"
    db.commit()
    return {"success": True, "status": task.status}
