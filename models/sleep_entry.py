"""
models/sleep_entry.py
---------------------
Daily sleep record — the primary unit of data in the system.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class SleepEntry(Base):
    __tablename__ = "sleep_entries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    entry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    bedtime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    wake_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sleep_duration_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    sleep_quality: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-10
    wbtb_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    wbtb_duration_mins: Mapped[int | None] = mapped_column(Integer, nullable=True)
    nap_taken: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    nap_duration_mins: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Tracks whether this row was created via import (wizard / CSV)
    # vs. live daily logging. ML trainer can use this as a feature weight.
    is_imported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship("User", back_populates="sleep_entries")  # noqa: F821
    dream_entries: Mapped[list["DreamEntry"]] = relationship(  # noqa: F821
        "DreamEntry", back_populates="sleep_entry"
    )
    technique_logs: Mapped[list["TechniqueLog"]] = relationship(  # noqa: F821
        "TechniqueLog", back_populates="sleep_entry"
    )

    def __repr__(self) -> str:
        return f"<SleepEntry user={self.user_id} date={self.entry_date} hrs={self.sleep_duration_hours}>"
