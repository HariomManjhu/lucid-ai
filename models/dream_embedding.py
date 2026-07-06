"""
models/dream_embedding.py
-------------------------
Stores the Gemini vector embedding for each dream journal entry.
Uses pgvector's VECTOR type for native nearest-neighbor search.

gemini-embedding-001 produces 3072-dimensional vectors.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from config.constants import EMBEDDING_DIMENSION
from database.connection import Base


class DreamEmbedding(Base):
    __tablename__ = "dream_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    dream_entry_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dream_entries.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,   # One embedding per dream entry
        index=True,
    )
    # Denormalised for faster per-user similarity queries
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # gemini-embedding-001 produces 3072-dimensional vectors
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSION), nullable=False)

    # Track which model produced this embedding so we can re-embed if we upgrade
    model_version: Mapped[str] = mapped_column(
        String(100), nullable=False, default="gemini-embedding-001"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    dream_entry: Mapped["DreamEntry"] = relationship(  # noqa: F821
        "DreamEntry", back_populates="embedding"
    )

    def __repr__(self) -> str:
        return f"<DreamEmbedding dream_entry={self.dream_entry_id} model={self.model_version!r}>"
