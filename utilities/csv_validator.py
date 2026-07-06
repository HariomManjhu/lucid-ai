"""
utilities/csv_validator.py
--------------------------
Standalone CSV validation for the historical data import flow.

Why standalone (not inside import_service)?
- Testable independently of the database.
- Can be called from both the CSV upload page and the backfill wizard.
- Pure function: takes a DataFrame, returns (cleaned_df, errors_dict).

Validation rules (from architecture plan):
  ✅  Required columns present
  ✅  Date is valid format
  ✅  Date is not in the future
  ✅  Duplicate dates within the upload are flagged
  ✅  sleep_hours in [0, 24]
  ✅  was_lucid coerceable to bool
  ✅  recall_quality in [1, 5]
  ⚠️  sleep_hours > 14 → warning (not rejected)
  ✅  technique is a known value (or empty)
"""

from datetime import date
from typing import Any
import pandas as pd

from config.constants import CSV_REQUIRED_COLUMNS, CSV_OPTIONAL_COLUMNS, Technique, MAX_BACKFILL_DAYS


# ── Type definitions ──────────────────────────────────────────────────────────
ValidationResult = tuple[pd.DataFrame, dict[str, list[str]]]
# (cleaned rows with no errors, {date_str: [error messages]})


VALID_TECHNIQUES = {t.value for t in Technique}

BOOL_TRUE_VALUES  = {"true", "yes", "y", "1", "1.0"}
BOOL_FALSE_VALUES = {"false", "no", "n", "0", "0.0", ""}


def _coerce_bool(value: Any) -> bool | None:
    """Convert common boolean representations to Python bool."""
    if isinstance(value, bool):
        return value
    if pd.isna(value):
        return None
    s = str(value).strip().lower()
    if s in BOOL_TRUE_VALUES:
        return True
    if s in BOOL_FALSE_VALUES:
        return False
    return None  # unparseable


def validate_csv(df: pd.DataFrame) -> ValidationResult:
    """
    Validate and clean a raw uploaded DataFrame.

    Args:
        df: Raw DataFrame from pd.read_csv().

    Returns:
        (valid_df, errors) where:
          - valid_df contains only rows that passed all hard checks.
          - errors is a dict mapping date strings to lists of error messages.
            Rows with errors are excluded from valid_df.

    Warnings (non-blocking) are added to errors with a "⚠️" prefix.
    """
    errors: dict[str, list[str]] = {}
    clean_rows: list[dict] = []

    # ── 1. Column check ───────────────────────────────────────────────────────
    actual_cols = {c.strip().lower() for c in df.columns}
    missing = [c for c in CSV_REQUIRED_COLUMNS if c not in actual_cols]
    if missing:
        # Can't proceed row-by-row without required columns
        errors["__file__"] = [f"Missing required columns: {', '.join(missing)}"]
        return pd.DataFrame(), errors

    # Normalise column names
    df.columns = [c.strip().lower() for c in df.columns]

    # ── 2. Duplicate dates within the file ────────────────────────────────────
    date_counts = df["date"].value_counts()
    dup_dates = set(date_counts[date_counts > 1].index.astype(str))

    # ── 3. Row-by-row validation ──────────────────────────────────────────────
    today = date.today()
    seen_dates: set[str] = set()

    for idx, row in df.iterrows():
        row_errors: list[str] = []
        date_str = str(row.get("date", "")).strip()

        # ── Date ─────────────────────────────────────────────────────────────
        try:
            entry_date = pd.to_datetime(date_str).date()
        except Exception:
            errors[date_str or f"row_{idx}"] = [f"Invalid date format: '{date_str}'"]
            continue

        date_key = str(entry_date)

        if entry_date > today:
            row_errors.append("Date is in the future — skipped.")
            errors[date_key] = row_errors
            continue

        earliest_allowed = today.replace(year=today.year - 1)  # max 1 year back
        if entry_date < earliest_allowed:
            row_errors.append(f"Date {date_key} is more than 1 year ago — skipped.")
            errors[date_key] = row_errors
            continue

        if date_key in seen_dates:
            row_errors.append("Duplicate date in this file — only the first row is imported.")
            errors[date_key] = row_errors
            continue
        seen_dates.add(date_key)

        # ── sleep_hours ───────────────────────────────────────────────────────
        try:
            sleep_hours = float(row["sleep_hours"])
            if not (0.0 <= sleep_hours <= 24.0):
                row_errors.append(f"sleep_hours={sleep_hours} is outside [0, 24].")
            elif sleep_hours > 14:
                row_errors.append(f"⚠️ sleep_hours={sleep_hours} looks high (>14h). Imported anyway.")
        except (ValueError, TypeError):
            row_errors.append(f"sleep_hours '{row.get('sleep_hours')}' is not a number.")
            sleep_hours = None

        # ── was_lucid ─────────────────────────────────────────────────────────
        was_lucid = _coerce_bool(row.get("was_lucid"))
        if was_lucid is None and str(row.get("was_lucid", "")).strip() != "":
            row_errors.append(
                f"was_lucid='{row.get('was_lucid')}' is not recognised. Use Y/N or True/False."
            )
            was_lucid = False  # default

        try:
            recall_quality = int(float(row.get("recall_quality", 3)))
            if not (1 <= recall_quality <= 5):
                row_errors.append(f"⚠️ recall_quality={recall_quality} must be between 1 and 5. Defaulting to 3.")
                recall_quality = 3  # default
        except (ValueError, TypeError):
            recall_quality = 3

        # ── technique ─────────────────────────────────────────────────────────
        technique = str(row.get("technique", "NONE")).strip().upper()
        if technique not in VALID_TECHNIQUES:
            row_errors.append(
                f"⚠️ technique='{technique}' not recognised. Will be stored as NONE."
            )
            technique = "NONE"

        # ── Optional fields ───────────────────────────────────────────────────
        sleep_quality_raw = row.get("sleep_quality")
        try:
            sleep_quality = int(float(sleep_quality_raw)) if pd.notna(sleep_quality_raw) else None
            if sleep_quality and not (1 <= sleep_quality <= 5):
                sleep_quality = None
        except (ValueError, TypeError):
            sleep_quality = None

        stress_level_raw = row.get("stress_level")
        try:
            stress_level = int(float(stress_level_raw)) if pd.notna(stress_level_raw) else None
            if stress_level and not (1 <= stress_level <= 5):
                stress_level = None
        except (ValueError, TypeError):
            stress_level = None

        wbtb_used = _coerce_bool(row.get("wbtb_used")) or False
        notes = str(row.get("notes", "")).strip() or None

        # Hard errors → exclude row
        hard_errors = [e for e in row_errors if not e.startswith("⚠️")]
        if hard_errors:
            errors[date_key] = row_errors
            continue

        # Soft warnings → include row but record warning
        if row_errors:
            errors[date_key] = row_errors

        clean_rows.append({
            "entry_date":         entry_date,
            "sleep_hours":        sleep_hours,
            "sleep_quality":      sleep_quality,
            "was_lucid":          was_lucid if was_lucid is not None else False,
            "recall_quality":     recall_quality,
            "technique":          technique,
            "wbtb_used":          wbtb_used,
            "stress_level":       stress_level,
            "notes":              notes,
        })

    valid_df = pd.DataFrame(clean_rows) if clean_rows else pd.DataFrame()
    return valid_df, errors


def generate_csv_template() -> str:
    """Return a CSV template string with headers + one sample row."""
    headers = CSV_REQUIRED_COLUMNS + CSV_OPTIONAL_COLUMNS
    sample = [
        "2024-06-15",   # date
        "7.5",          # sleep_hours
        "MILD",         # technique
        "N",            # was_lucid
        "3",            # recall_quality
        "23:00",        # bedtime
        "06:30",        # wake_time
        "3",            # sleep_quality
        "N",            # wbtb_used
        "2",            # stress_level
        "Felt rested",  # notes
    ]
    return ",".join(headers) + "\n" + ",".join(sample) + "\n"
