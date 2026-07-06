"""
services/entry_service.py
--------------------------
Business logic for creating and reading all daily log entries:
  - Sleep entries
  - Dream journal entries
  - Technique logs
  - Habit logs
  - Reality check logs

Design rules:
  - No Streamlit imports — pure Python.
  - Validate via Pydantic schemas before touching the DB.
  - Upsert pattern for habit/reality-check logs (one per user per day).
  - Invalidate cached coaching cards when new data arrives.
"""

import uuid
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import and_
from sqlalchemy.exc import SQLAlchemyError

from models.sleep_entry import SleepEntry
from models.dream_entry import DreamEntry
from models.technique_log import TechniqueLog
from models.habit_log import HabitLog
from models.reality_check_log import RealityCheckLog
from models.coaching_card import CoachingCard
from schemas.sleep_schema import SleepEntryCreate
from schemas.dream_schema import (
    DreamEntryCreate, TechniqueLogCreate,
    HabitLogCreate, RealityCheckLogCreate,
)
from config.constants import Technique


# ── Custom exceptions ─────────────────────────────────────────────────────────

class DuplicateEntryError(Exception):
    """Raised when a sleep entry already exists for this user+date."""
    pass


class InvalidTechniqueError(Exception):
    """Raised when an unrecognised technique name is provided."""
    pass


# ── Helpers ───────────────────────────────────────────────────────────────────

def _invalidate_coaching_card(db: Session, user_id: uuid.UUID) -> None:
    """
    Mark today's coaching card as stale when new data arrives.
    The coaching service will regenerate it on next access.
    """
    today = date.today()
    card = (
        db.query(CoachingCard)
        .filter(
            CoachingCard.user_id == user_id,
            CoachingCard.generated_for_date == today,
            CoachingCard.invalidated_at.is_(None),
        )
        .first()
    )
    if card:
        card.invalidated_at = datetime.now(timezone.utc)


# ── Sleep entries ─────────────────────────────────────────────────────────────

def create_sleep_entry(
    db: Session,
    user_id: uuid.UUID,
    data: SleepEntryCreate,
) -> SleepEntry:
    """
    Create a sleep entry for the given user and date.

    Raises:
        DuplicateEntryError: If an entry already exists for this user+date.
    """
    existing = (
        db.query(SleepEntry)
        .filter(
            SleepEntry.user_id == user_id,
            SleepEntry.entry_date == data.entry_date,
        )
        .first()
    )
    if existing:
        raise DuplicateEntryError(
            f"A sleep entry for {data.entry_date} already exists. "
            "Edit the existing entry instead."
        )

    entry = SleepEntry(
        user_id=user_id,
        entry_date=data.entry_date,
        bedtime=data.bedtime,
        wake_time=data.wake_time,
        sleep_duration_hours=data.sleep_duration_hours,
        sleep_quality=data.sleep_quality,
        wbtb_used=data.wbtb_used,
        wbtb_duration_mins=data.wbtb_duration_mins,
        nap_taken=data.nap_taken,
        nap_duration_mins=data.nap_duration_mins,
        is_imported=data.is_imported,
    )
    db.add(entry)
    db.flush()
    _invalidate_coaching_card(db, user_id)
    return entry


def get_sleep_entries(
    db: Session,
    user_id: uuid.UUID,
    limit: int = 90,
) -> list[SleepEntry]:
    """Fetch the most recent N sleep entries for a user, newest first."""
    return (
        db.query(SleepEntry)
        .filter(SleepEntry.user_id == user_id)
        .order_by(SleepEntry.entry_date.desc())
        .limit(limit)
        .all()
    )


def get_sleep_entry_for_date(
    db: Session,
    user_id: uuid.UUID,
    entry_date: date,
) -> Optional[SleepEntry]:
    """Return the sleep entry for a specific date, or None."""
    return (
        db.query(SleepEntry)
        .filter(
            SleepEntry.user_id == user_id,
            SleepEntry.entry_date == entry_date,
        )
        .first()
    )


def count_entries(db: Session, user_id: uuid.UUID) -> int:
    """
    Return total number of sleep entries (including imports).
    Used by the ML gate to check if training is possible.
    """
    return db.query(SleepEntry).filter(SleepEntry.user_id == user_id).count()


# ── Dream entries ─────────────────────────────────────────────────────────────

def create_dream_entry(
    db: Session,
    user_id: uuid.UUID,
    data: DreamEntryCreate,
) -> DreamEntry:
    """Create a dream journal entry linked optionally to a sleep session."""
    entry = DreamEntry(
        user_id=user_id,
        sleep_entry_id=data.sleep_entry_id,
        entry_date=data.entry_date,
        journal_text=data.journal_text,
        is_lucid=data.is_lucid,
        lucid_duration_mins=data.lucid_duration_mins,
        lucid_control_level=data.lucid_control_level,
        recall_quality=data.recall_quality,
        emotional_tone=data.emotional_tone,
        dream_signs_noted=data.dream_signs_noted,
        is_imported=data.is_imported,
    )
    db.add(entry)
    db.flush()
    _invalidate_coaching_card(db, user_id)

    # Generate embedding for real-time daily entries synchronously (skipped for bulk imports)
    if not data.is_imported:
        from services.embedding_service import (
            InvalidEmbeddingDimensionError,
            generate_and_save_embedding,
        )
        try:
            generate_and_save_embedding(db, entry.id)
        except (InvalidEmbeddingDimensionError, SQLAlchemyError):
            raise
        except Exception:
            # Graceful degradation: don't crash dream creation if Gemini/DB connection has an issue
            pass

    return entry


def get_dream_entries(
    db: Session,
    user_id: uuid.UUID,
    limit: int = 90,
) -> list[DreamEntry]:
    """Fetch the most recent N dream entries, newest first."""
    return (
        db.query(DreamEntry)
        .filter(DreamEntry.user_id == user_id)
        .order_by(DreamEntry.entry_date.desc())
        .limit(limit)
        .all()
    )


def get_lucid_dream_count(db: Session, user_id: uuid.UUID) -> int:
    """Return total number of lucid dreams recorded."""
    return (
        db.query(DreamEntry)
        .filter(DreamEntry.user_id == user_id, DreamEntry.is_lucid.is_(True))
        .count()
    )


# ── Technique logs ────────────────────────────────────────────────────────────

def create_technique_log(
    db: Session,
    user_id: uuid.UUID,
    data: TechniqueLogCreate,
) -> TechniqueLog:
    """
    Log a technique attempt.

    Raises:
        InvalidTechniqueError: If the technique name is not in the Technique enum.
    """
    valid_techniques = {t.value for t in Technique}
    if data.technique_name not in valid_techniques:
        raise InvalidTechniqueError(
            f"Unknown technique '{data.technique_name}'. "
            f"Valid options: {sorted(valid_techniques)}"
        )

    log = TechniqueLog(
        user_id=user_id,
        sleep_entry_id=data.sleep_entry_id,
        technique_name=data.technique_name,
        execution_quality=data.execution_quality,
        duration_mins=data.duration_mins,
        notes=data.notes,
    )
    db.add(log)
    db.flush()
    return log


# ── Habit logs ────────────────────────────────────────────────────────────────

def upsert_habit_log(
    db: Session,
    user_id: uuid.UUID,
    data: HabitLogCreate,
) -> HabitLog:
    """
    Create or update today's habit log (one per user per day).
    Uses upsert so re-submitting the form doesn't create duplicates.
    """
    existing = (
        db.query(HabitLog)
        .filter(
            HabitLog.user_id == user_id,
            HabitLog.entry_date == data.entry_date,
        )
        .first()
    )

    if existing:
        # Update in place
        existing.caffeine_intake = data.caffeine_intake
        existing.alcohol_consumed = data.alcohol_consumed
        existing.exercise_done = data.exercise_done
        existing.screen_time_before_bed_mins = data.screen_time_before_bed_mins
        existing.stress_level = data.stress_level
        existing.meditation_done = data.meditation_done
        existing.meditation_duration_mins = data.meditation_duration_mins
        db.flush()
        return existing

    log = HabitLog(
        user_id=user_id,
        entry_date=data.entry_date,
        caffeine_intake=data.caffeine_intake,
        alcohol_consumed=data.alcohol_consumed,
        exercise_done=data.exercise_done,
        screen_time_before_bed_mins=data.screen_time_before_bed_mins,
        stress_level=data.stress_level,
        meditation_done=data.meditation_done,
        meditation_duration_mins=data.meditation_duration_mins,
        is_imported=data.is_imported,
    )
    db.add(log)
    db.flush()
    return log


# ── Reality check logs ────────────────────────────────────────────────────────

def upsert_reality_check_log(
    db: Session,
    user_id: uuid.UUID,
    data: RealityCheckLogCreate,
) -> RealityCheckLog:
    """Create or update today's reality check log."""
    existing = (
        db.query(RealityCheckLog)
        .filter(
            RealityCheckLog.user_id == user_id,
            RealityCheckLog.entry_date == data.entry_date,
        )
        .first()
    )

    if existing:
        existing.checks_performed = data.checks_performed
        existing.method_used = data.method_used
        db.flush()
        return existing

    log = RealityCheckLog(
        user_id=user_id,
        entry_date=data.entry_date,
        checks_performed=data.checks_performed,
        method_used=data.method_used,
    )
    db.add(log)
    db.flush()
    return log
