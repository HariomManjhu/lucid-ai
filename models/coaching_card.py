"""
models/coaching_card.py
-----------------------
A generated coaching recommendation for a specific user and date.
Caches the LLM output to avoid regenerating on every page load.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class CoachingCard(Base):
    __tablename__ = "coaching_cards"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    generated_for_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # ── Pipeline outputs (auditable) ──────────────────────────────────────────
    # Stores the raw stats + ML findings that were fed to the LLM.
    # This is the "source of truth" — we can re-run the LLM prompt
    # on this data without touching the DB again.
    raw_findings: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # Structured list of recommendations:
    # [{"type": "technique", "action": "Switch to WBTB", "reason": "..."}]
    recommendations: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    # ── LLM output ────────────────────────────────────────────────────────────
    explanation_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    technique_suggestion: Mapped[str | None] = mapped_column(String(50), nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # ── User feedback ─────────────────────────────────────────────────────────
    was_followed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    outcome_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-5

    # ── Cache control ─────────────────────────────────────────────────────────
    # Set to non-null when new data arrives and this card is stale
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship("User", back_populates="coaching_cards")  # noqa: F821

    @property
    def is_valid(self) -> bool:
        """Returns True if this card has not been invalidated."""
        return self.invalidated_at is None

    def __repr__(self) -> str:
        return f"<CoachingCard user={self.user_id} date={self.generated_for_date} valid={self.is_valid}>"
