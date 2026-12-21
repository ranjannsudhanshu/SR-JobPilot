from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import get_db
from app.models.agent_settings import AgentSettings
from app.models.user import User

router = APIRouter(prefix="/api/agent", tags=["Personal AI career agent"])


class AgentSettingsUpdate(BaseModel):
    background_search_enabled: bool | None = None
    gmail_monitor_enabled: bool | None = None
    daily_report_enabled: bool | None = None
    search_interval_hours: int | None = Field(default=None, ge=1, le=24)


def get_or_create_settings(db: Session, user_id: int) -> AgentSettings:
    settings = db.query(AgentSettings).filter_by(user_id=user_id).first()
    if not settings:
        settings = AgentSettings(user_id=user_id)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.get("/settings")
def read_agent_settings(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = get_or_create_settings(db, current_user.id)
    return {"success": True, "settings": {
        "background_search_enabled": row.background_search_enabled,
        "gmail_monitor_enabled": row.gmail_monitor_enabled,
        "daily_report_enabled": row.daily_report_enabled,
        "search_interval_hours": row.search_interval_hours,
        "last_search_at": row.last_search_at,
        "last_gmail_scan_at": row.last_gmail_scan_at,
    }}


@router.put("/settings")
def update_agent_settings(data: AgentSettingsUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = get_or_create_settings(db, current_user.id)
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(row, key, value)
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return {"success": True, "message": "Your cloud agent preferences have been saved.", "settings": {
        "background_search_enabled": row.background_search_enabled,
        "gmail_monitor_enabled": row.gmail_monitor_enabled,
        "daily_report_enabled": row.daily_report_enabled,
        "search_interval_hours": row.search_interval_hours,
    }}


@router.post("/run-now")
async def run_agent_now(current_user: User = Depends(get_current_user)):
    raise HTTPException(501, "On-demand execution will be enabled after the cloud worker is deployed. Use the normal job search and Gmail scan actions meanwhile.")
