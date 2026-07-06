"""
models/technique_log.py
-----------------------
Records which induction technique a user attempted on a given night,
along with self-assessed execution quality.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class TechniqueLog(Base):
    __tablename__ = "technique_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sleep_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sleep_entries.id", ondelete="SET NULL"), nullable=True
    )

    # Stored as string; validated against Technique enum in the service layer
    technique_name: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    execution_quality: Mapped[int | None] = mapped_column(Integer, nullable=True) # 1-10
    duration_mins: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_imported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship("User", back_populates="technique_logs")  # noqa: F821
    sleep_entry: Mapped["SleepEntry | None"] = relationship(  # noqa: F821
        "SleepEntry", back_populates="technique_logs"
    )

    def __repr__(self) -> str:
        return f"<TechniqueLog user={self.user_id} technique={self.technique_name!r}>"
