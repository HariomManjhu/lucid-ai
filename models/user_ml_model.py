"""
models/user_ml_model.py
-----------------------
Metadata about the per-user trained ML model.
The actual model binary is stored on disk (ml/models/<user_id>.joblib).
This table stores training metrics and feature importances so the LLM
can explain what the model learned without loading the binary.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class UserMLModel(Base):
    __tablename__ = "user_ml_models"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True, unique=True,  # one record per user
    )

    # Model identity
    model_type: Mapped[str] = mapped_column(String(100), nullable=False, default="logistic_regression")
    model_path: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Training metrics
    training_samples: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cv_auc_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Feature info (stored as JSONB list)
    feature_names: Mapped[list | None] = mapped_column(JSONB, nullable=True, default=list)

    # Training lifecycle
    last_trained_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")
    # "pending" | "trained" | "failed" | "error"

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship("User", back_populates="ml_models")  # noqa: F821

    def __repr__(self) -> str:
        return (
            f"<UserMLModel user={self.user_id} type={self.model_type!r} "
            f"status={self.status!r} auc={self.cv_auc_score}>"
        )
