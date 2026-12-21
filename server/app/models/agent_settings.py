from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utc_now():
    return datetime.now(timezone.utc)


class AgentSettings(Base):
    __tablename__ = "agent_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    background_search_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gmail_monitor_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    daily_report_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    daily_digest_email_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    search_interval_hours: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    last_search_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    search_failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    search_retry_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    search_lock_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_gmail_scan_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_daily_digest_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
