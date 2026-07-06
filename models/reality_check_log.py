"""
models/reality_check_log.py
----------------------------
Tracks how many reality checks a user performed during the day
and which method they used. Daytime awareness is a leading indicator
of lucid dream frequency.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class RealityCheckLog(Base):
    __tablename__ = "reality_check_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    entry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    checks_performed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    method_used: Mapped[str | None] = mapped_column(
        String(50), nullable=True  # validated against RealityCheckMethod enum in service layer
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship("User", back_populates="reality_check_logs")  # noqa: F821

    def __repr__(self) -> str:
        return f"<RealityCheckLog user={self.user_id} date={self.entry_date} checks={self.checks_performed}>"
