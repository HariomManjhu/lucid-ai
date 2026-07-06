"""
schemas/dream_schema.py
-----------------------
Pydantic schemas for dream journal entries.
"""

from datetime import date, datetime
from typing import Optional
import uuid

from pydantic import BaseModel, Field


class DreamEntryCreate(BaseModel):
    """Validated input for creating a dream journal entry."""

    entry_date: date = Field(..., description="The date this dream is associated with")
    sleep_entry_id: Optional[uuid.UUID] = None   # Link to the night's sleep record
    journal_text: Optional[str] = Field(default=None, max_length=10_000)
    is_lucid: bool = False
    lucid_duration_mins: Optional[int] = Field(default=None, ge=0, le=480)
    lucid_control_level: Optional[int] = Field(default=None, ge=1, le=10)
    recall_quality: Optional[int] = Field(default=None, ge=1, le=10)
    emotional_tone: Optional[str] = None
    dream_signs_noted: Optional[list[str]] = None
    is_imported: bool = False


class DreamEntryRead(BaseModel):
    """Schema for reading a dream entry from the DB."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: uuid.UUID
    entry_date: date
    is_lucid: bool
    lucid_duration_mins: Optional[int]
    recall_quality: Optional[int]
    emotional_tone: Optional[str]
    dream_signs_noted: Optional[list[str]]
    is_imported: bool
    created_at: datetime


class TechniqueLogCreate(BaseModel):
    """Input for logging a technique attempt."""

    sleep_entry_id: Optional[uuid.UUID] = None
    technique_name: str = Field(..., min_length=1, max_length=50)
    execution_quality: Optional[int] = Field(default=None, ge=1, le=10)
    duration_mins: Optional[int] = Field(default=None, ge=0, le=240)
    notes: Optional[str] = Field(default=None, max_length=1000)


class HabitLogCreate(BaseModel):
    """Input for logging daily lifestyle habits."""

    entry_date: date
    caffeine_intake: Optional[str] = None   # "none" | "low" | "medium" | "high"
    alcohol_consumed: Optional[bool] = None
    exercise_done: Optional[bool] = None
    screen_time_before_bed_mins: Optional[int] = Field(default=None, ge=0, le=1440)
    stress_level: Optional[int] = Field(default=None, ge=1, le=10)
    meditation_done: Optional[bool] = None
    meditation_duration_mins: Optional[int] = Field(default=None, ge=0, le=480)
    is_imported: bool = False


class RealityCheckLogCreate(BaseModel):
    """Input for logging daily reality checks."""

    entry_date: date
    checks_performed: int = Field(default=0, ge=0, le=100)
    method_used: Optional[str] = None
