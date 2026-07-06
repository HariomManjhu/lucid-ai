"""
services/import_service.py
---------------------------
Business logic for bulk historical data import.

Responsibilities:
  1. Check for existing (user_id, entry_date) pairs — reject duplicates against live DB.
  2. Batch-write validated rows to sleep_entries, dream_entries, technique_logs.
  3. Create an audit row in import_sessions.
  4. Trigger ML gate re-check after import.

All imported rows are flagged with is_imported=True.
"""

import uuid
from datetime import date, datetime, timezone
from typing import Optional

import pandas as pd
from sqlalchemy.orm import Session

from models.import_session import ImportSession
from models.sleep_entry import SleepEntry
from models.dream_entry import DreamEntry
from models.technique_log import TechniqueLog
from models.habit_log import HabitLog
from config.constants import ImportMethod, ImportStatus
from utilities.csv_validator import validate_csv


# ── Duplicate detection against live DB ──────────────────────────────────────

def get_existing_dates(db: Session, user_id: uuid.UUID) -> set[date]:
    """Return the set of dates already in sleep_entries for this user."""
    rows = (
        db.query(SleepEntry.entry_date)
        .filter(SleepEntry.user_id == user_id)
        .all()
    )
    return {r.entry_date for r in rows}


# ── Import session audit ───────────────────────────────────────────────────────

def _create_import_session(
    db: Session,
    user_id: uuid.UUID,
    method: str,
    rows_submitted: int,
    rows_accepted: int,
    rows_rejected: int,
    validation_errors: dict,
    date_range_start: Optional[date],
    date_range_end: Optional[date],
    status: str,
) -> ImportSession:
    session = ImportSession(
        user_id=user_id,
        import_method=method,
        rows_submitted=rows_submitted,
        rows_accepted=rows_accepted,
        rows_rejected=rows_rejected,
        validation_errors=validation_errors,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        status=status,
    )
    db.add(session)
    db.flush()
    return session


# ── Core import function ───────────────────────────────────────────────────────

def import_rows(
    db: Session,
    user_id: uuid.UUID,
    valid_df: pd.DataFrame,
    method: str,
    all_errors: dict,
    rows_submitted: int,
) -> ImportSession:
    """
    Write validated rows to the database and create an audit record.

    Args:
        db:             Active SQLAlchemy session.
        user_id:        The user importing data.
        valid_df:       DataFrame of pre-validated rows from csv_validator.
        method:         "wizard" or "csv".
        all_errors:     Error dict from validation (for the audit log).
        rows_submitted: Total rows the user tried to import.

    Returns:
        The created ImportSession audit record.
    """
    if valid_df.empty:
        return _create_import_session(
            db, user_id, method,
            rows_submitted=rows_submitted,
            rows_accepted=0,
            rows_rejected=rows_submitted,
            validation_errors=all_errors,
            date_range_start=None,
            date_range_end=None,
            status=ImportStatus.FAILED.value,
        )

    # Filter out dates already in the DB for this user
    existing_dates = get_existing_dates(db, user_id)
    db_duplicate_rows = valid_df[valid_df["entry_date"].isin(existing_dates)]
    importable_df = valid_df[~valid_df["entry_date"].isin(existing_dates)].copy()

    # Record DB-level duplicates in the error log
    for _, dup_row in db_duplicate_rows.iterrows():
        date_key = str(dup_row["entry_date"])
        existing = all_errors.get(date_key, [])
        existing.append("Already exists in your account — skipped.")
        all_errors[date_key] = existing

    rows_accepted = 0
    rows_rejected = rows_submitted - len(importable_df)

    for _, row in importable_df.iterrows():
        entry_date: date = row["entry_date"]

        # ── Sleep entry ───────────────────────────────────────────────────────
        sleep = SleepEntry(
            user_id=user_id,
            entry_date=entry_date,
            sleep_duration_hours=float(row["sleep_hours"]) if pd.notna(row.get("sleep_hours")) else None,
            sleep_quality=int(row["sleep_quality"]) if pd.notna(row.get("sleep_quality")) else None,
            wbtb_used=bool(row.get("wbtb_used", False)),
            is_imported=True,
        )
        db.add(sleep)
        db.flush()  # get sleep.id

        # ── Dream entry ───────────────────────────────────────────────────────
        dream = DreamEntry(
            user_id=user_id,
            sleep_entry_id=sleep.id,
            entry_date=entry_date,
            journal_text=str(row["notes"]) if pd.notna(row.get("notes")) else None,
            is_lucid=bool(row.get("was_lucid", False)),
            recall_quality=int(row["recall_quality"]) if pd.notna(row.get("recall_quality")) else None,
            is_imported=True,
        )
        db.add(dream)

        # ── Technique log ─────────────────────────────────────────────────────
        technique = str(row.get("technique", "NONE")).strip().upper()
        if technique and technique != "NONE":
            tech_log = TechniqueLog(
                user_id=user_id,
                sleep_entry_id=sleep.id,
                technique_name=technique,
                is_imported=True if hasattr(TechniqueLog, "is_imported") else None,
            )
            db.add(tech_log)

        # ── Habit log (if stress_level present) ───────────────────────────────
        if pd.notna(row.get("stress_level")):
            habit = HabitLog(
                user_id=user_id,
                entry_date=entry_date,
                stress_level=int(row["stress_level"]),
                is_imported=True,
            )
            db.add(habit)

        rows_accepted += 1

    date_range_start = importable_df["entry_date"].min() if not importable_df.empty else None
    date_range_end   = importable_df["entry_date"].max() if not importable_df.empty else None

    audit = _create_import_session(
        db, user_id, method,
        rows_submitted=rows_submitted,
        rows_accepted=rows_accepted,
        rows_rejected=rows_submitted - rows_accepted,
        validation_errors=all_errors,
        date_range_start=date_range_start,
        date_range_end=date_range_end,
        status=ImportStatus.COMPLETED.value if rows_accepted > 0 else ImportStatus.FAILED.value,
    )
    # Batch generate embeddings for newly imported entries
    from services.embedding_service import generate_embeddings_for_unembedded
    try:
        generate_embeddings_for_unembedded(db, user_id)
    except Exception:
        pass

    return audit


# ── CSV import entry point ────────────────────────────────────────────────────

def import_from_csv(
    db: Session,
    user_id: uuid.UUID,
    raw_df: pd.DataFrame,
) -> tuple[ImportSession, dict]:
    """
    Full pipeline: validate CSV → filter DB duplicates → import → audit.

    Returns:
        (ImportSession, errors_dict) — caller uses errors to render feedback UI.
    """
    valid_df, errors = validate_csv(raw_df)
    audit = import_rows(
        db=db,
        user_id=user_id,
        valid_df=valid_df,
        method=ImportMethod.CSV.value,
        all_errors=errors,
        rows_submitted=len(raw_df),
    )
    return audit, errors


# ── Wizard import entry point ─────────────────────────────────────────────────

def import_from_wizard(
    db: Session,
    user_id: uuid.UUID,
    wizard_df: pd.DataFrame,
) -> tuple[ImportSession, dict]:
    """
    Import rows collected from the backfill wizard UI.
    wizard_df already has the correct column names from the wizard component.

    Returns:
        (ImportSession, errors_dict)
    """
    valid_df, errors = validate_csv(wizard_df)
    audit = import_rows(
        db=db,
        user_id=user_id,
        valid_df=valid_df,
        method=ImportMethod.WIZARD.value,
        all_errors=errors,
        rows_submitted=len(wizard_df),
    )
    return audit, errors
