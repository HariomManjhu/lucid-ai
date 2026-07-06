"""
models/user.py
--------------
User account model.
"""

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.connection import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)
    streak_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # ── Personal / Physical Profile ───────────────────────────────────────────
    display_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    bio: Mapped[str | None] = mapped_column(String(500), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(30), nullable=True)
    height_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    experience_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    lucid_goals: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # ── Relationships ─────────────────────────────────────────────────────────
    sleep_entries: Mapped[list["SleepEntry"]] = relationship(  # noqa: F821
        "SleepEntry", back_populates="user", cascade="all, delete-orphan"
    )
    dream_entries: Mapped[list["DreamEntry"]] = relationship(  # noqa: F821
        "DreamEntry", back_populates="user", cascade="all, delete-orphan"
    )
    technique_logs: Mapped[list["TechniqueLog"]] = relationship(  # noqa: F821
        "TechniqueLog", back_populates="user", cascade="all, delete-orphan"
    )
    habit_logs: Mapped[list["HabitLog"]] = relationship(  # noqa: F821
        "HabitLog", back_populates="user", cascade="all, delete-orphan"
    )
    reality_check_logs: Mapped[list["RealityCheckLog"]] = relationship(  # noqa: F821
        "RealityCheckLog", back_populates="user", cascade="all, delete-orphan"
    )
    coaching_cards: Mapped[list["CoachingCard"]] = relationship(  # noqa: F821
        "CoachingCard", back_populates="user", cascade="all, delete-orphan"
    )
    import_sessions: Mapped[list["ImportSession"]] = relationship(  # noqa: F821
        "ImportSession", back_populates="user", cascade="all, delete-orphan"
    )
    ml_models: Mapped[list["UserMLModel"]] = relationship(  # noqa: F821
        "UserMLModel", back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r}>"
