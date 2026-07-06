"""
models/dream_entry.py
---------------------
A dream journal entry, linked optionally to a sleep session.
One sleep entry can have multiple dream records (e.g., multiple dreams per night).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Integer,
    String, Text, func,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class DreamEntry(Base):
    __tablename__ = "dream_entries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Nullable — a dream can be logged without an associated sleep entry
    sleep_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sleep_entries.id", ondelete="SET NULL"), nullable=True
    )
    entry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # ── Dream Content ─────────────────────────────────────────────────────────
    journal_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_lucid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    lucid_duration_mins: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lucid_control_level: Mapped[int | None] = mapped_column(Integer, nullable=True)   # 1-10
    recall_quality: Mapped[int | None] = mapped_column(Integer, nullable=True)        # 1-10
    emotional_tone: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # User-flagged recurring signs (e.g., ["school", "flying", "being chased"])
    # Stored as PostgreSQL ARRAY for efficient querying
    dream_signs_noted: Mapped[list[str] | None] = mapped_column(
        ARRAY(String), nullable=True
    )

    is_imported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship("User", back_populates="dream_entries")  # noqa: F821
    sleep_entry: Mapped["SleepEntry | None"] = relationship(  # noqa: F821
        "SleepEntry", back_populates="dream_entries"
    )
    embedding: Mapped["DreamEmbedding | None"] = relationship(  # noqa: F821
        "DreamEmbedding", back_populates="dream_entry", uselist=False,
        cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<DreamEntry user={self.user_id} date={self.entry_date} lucid={self.is_lucid}>"
