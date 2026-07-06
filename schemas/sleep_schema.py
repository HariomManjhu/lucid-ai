"""
schemas/sleep_schema.py
-----------------------
Pydantic schemas for sleep entry creation and reading.

Why separate schemas from ORM models?
- ORM models are for DB interaction (SQLAlchemy).
- Schemas are for input validation (Pydantic).
- Keeps the service layer clean: validate first, then write to DB.
"""

from datetime import date, datetime
from typing import Optional
import uuid

from pydantic import BaseModel, Field, model_validator


class SleepEntryCreate(BaseModel):
    """Validated input for creating a sleep entry."""

    entry_date: date = Field(..., description="The date this sleep session is for")
    bedtime: Optional[datetime] = None
    wake_time: Optional[datetime] = None
    sleep_duration_hours: Optional[float] = Field(
        default=None, ge=0.0, le=24.0,
        description="Total sleep in hours (auto-computed if bedtime+wake_time provided)"
    )
    sleep_quality: Optional[int] = Field(default=None, ge=1, le=10)
    wbtb_used: bool = False
    wbtb_duration_mins: Optional[int] = Field(default=None, ge=0, le=180)
    nap_taken: bool = False
    nap_duration_mins: Optional[int] = Field(default=None, ge=0, le=480)
    is_imported: bool = False

    @model_validator(mode="after")
    def compute_sleep_duration(self) -> "SleepEntryCreate":
        """Auto-compute duration from bedtime + wake_time if not explicitly provided."""
        if self.sleep_duration_hours is None and self.bedtime and self.wake_time:
            delta = self.wake_time - self.bedtime
            hours = delta.total_seconds() / 3600
            # Handle overnight sleep (wake_time next day)
            if hours < 0:
                hours += 24
            self.sleep_duration_hours = round(hours, 2)
        return self


class SleepEntryRead(BaseModel):
    """Schema for reading a sleep entry back from the DB."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: uuid.UUID
    entry_date: date
    sleep_duration_hours: Optional[float]
    sleep_quality: Optional[int]
    wbtb_used: bool
    nap_taken: bool
    is_imported: bool
    created_at: datetime
