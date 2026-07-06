"""
models/habit_log.py
--------------------
Daily lifestyle habits that may correlate with lucid dream frequency.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class HabitLog(Base):
    __tablename__ = "habit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    entry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # ── Lifestyle Factors ─────────────────────────────────────────────────────
    caffeine_intake: Mapped[str | None] = mapped_column(
        String(20), nullable=True  # "none" | "low" | "medium" | "high"
    )
    alcohol_consumed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    exercise_done: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    screen_time_before_bed_mins: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stress_level: Mapped[int | None] = mapped_column(Integer, nullable=True) # 1-10
    meditation_done: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    meditation_duration_mins: Mapped[int | None] = mapped_column(Integer, nullable=True)

    is_imported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship("User", back_populates="habit_logs")  # noqa: F821

    def __repr__(self) -> str:
        return f"<HabitLog user={self.user_id} date={self.entry_date}>"
