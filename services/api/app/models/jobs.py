"""price_fetch_jobs — audit log of data-pipeline runs.

One row per collector run per platform; backs the admin data-freshness
panel and the scheduled-refresh story.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.base import Base
from .common import TimestampMixin, new_uuid


class PriceFetchJob(TimestampMixin, Base):
    __tablename__ = "price_fetch_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'done', 'failed')",
            name="ck_fetch_jobs_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    platform_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("platforms.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False)
    items_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_matched: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    platform: Mapped["Platform"] = relationship()
