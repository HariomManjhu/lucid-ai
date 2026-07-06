"""
models/import_session.py
-------------------------
Audit log for every bulk import attempt (wizard or CSV).
Lets us show users what was accepted/rejected and diagnose issues.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class ImportSession(Base):
    __tablename__ = "import_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    import_method: Mapped[str] = mapped_column(String(20), nullable=False)  # "wizard" | "csv"
    rows_submitted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_accepted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rows_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Per-row validation errors shown back to user:
    # {"2024-01-15": ["sleep_hours must be between 0 and 24"], ...}
    validation_errors: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    date_range_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_range_end: Mapped[date | None] = mapped_column(Date, nullable=True)

    status: Mapped[str] = mapped_column(
        String(20), default="pending", nullable=False
    )  # "pending" | "completed" | "failed"

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship("User", back_populates="import_sessions")  # noqa: F821

    def __repr__(self) -> str:
        return (
            f"<ImportSession user={self.user_id} method={self.import_method!r} "
            f"accepted={self.rows_accepted}/{self.rows_submitted} status={self.status!r}>"
        )
