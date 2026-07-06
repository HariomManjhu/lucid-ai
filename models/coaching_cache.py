"""
models/coaching_cache.py
------------------------
Semi-static AI-generated coaching content, cached per user and content type.

Cache types
-----------
  sleep_profile       — Sleep personality / archetype (TTL: 7 days)
  monthly_analysis    — Long-term trend summary (TTL: 7 days)
  habit_recommendations — Personalised habit advice (TTL: 7 days)
  daily_tip           — Today's motivation / coaching tip (TTL: 1 day)

Cache invalidation
------------------
  - Hash-based: if the SHA-256 of the source data changes, the cache is stale.
  - TTL-based: if expires_at is in the past, the cache is stale.
  - Manual: CoachingCacheService.invalidate_cache() can flush by type.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class CoachingCache(Base):
    __tablename__ = "coaching_cache"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        # Intentional: no FK — avoids circular import with User model at table-create time.
        # Integrity enforced via application logic.
        nullable=False,
        index=True,
    )

    # e.g. "sleep_profile", "monthly_analysis", "habit_recommendations", "daily_tip"
    cache_type: Mapped[str] = mapped_column(String(50), nullable=False)

    # The AI-generated markdown content
    generated_content: Mapped[str | None] = mapped_column(Text, nullable=True)

    # When this entry was generated
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # When this cache entry expires (absolute timestamp)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # SHA-256 hex digest of the source data dict that was fed to the AI.
    # If this changes, the cache must be regenerated regardless of expires_at.
    source_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Which Gemini model produced this output (for auditability / A-B testing)
    model_version: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # ── Constraints ───────────────────────────────────────────────────────────
    __table_args__ = (
        # One live cache entry per (user, type). Older entries are deleted on refresh.
        UniqueConstraint("user_id", "cache_type", name="uq_coaching_cache_user_type"),
        # Fast lookup by user
        Index("ix_coaching_cache_user_type", "user_id", "cache_type"),
    )

    def __repr__(self) -> str:
        return (
            f"<CoachingCache user={self.user_id} type={self.cache_type} "
            f"hash={self.source_hash[:8] if self.source_hash else 'None'}>"
        )
