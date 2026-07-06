"""
tests/test_services/test_import_service.py
-------------------------------------------
Tests for CSV validation and the import service.
"""

import pytest
import pandas as pd
from datetime import date, timedelta

from utilities.csv_validator import validate_csv, generate_csv_template
from services.import_service import import_from_wizard, get_existing_dates


TODAY      = date.today()
YESTERDAY  = TODAY - timedelta(days=1)
TWO_AGO    = TODAY - timedelta(days=2)
TOMORROW   = TODAY + timedelta(days=1)


def _make_df(**overrides) -> pd.DataFrame:
    """Build a minimal valid single-row DataFrame."""
    base = {
        "date":           [str(YESTERDAY)],
        "sleep_hours":    [7.5],
        "technique":      ["MILD"],
        "was_lucid":      ["N"],
        "recall_quality": [3],
    }
    base.update({k: [v] for k, v in overrides.items()})
    return pd.DataFrame(base)


# ── CSV Validator ─────────────────────────────────────────────────────────────

class TestCsvValidator:

    def test_valid_row_passes(self):
        valid_df, errors = validate_csv(_make_df())
        assert len(valid_df) == 1
        hard_errors = {k: v for k, v in errors.items()
                       if any(not e.startswith("⚠️") for e in v)}
        assert len(hard_errors) == 0

    def test_missing_required_column(self):
        df = _make_df()
        df = df.drop(columns=["sleep_hours"])
        valid_df, errors = validate_csv(df)
        assert len(valid_df) == 0
        assert "__file__" in errors

    def test_future_date_rejected(self):
        valid_df, errors = validate_csv(_make_df(date=str(TOMORROW)))
        assert len(valid_df) == 0

    def test_duplicate_dates_in_file(self):
        df = pd.concat([_make_df(), _make_df()], ignore_index=True)
        valid_df, errors = validate_csv(df)
        # Only one of the two duplicate rows should be accepted
        assert len(valid_df) == 1

    def test_invalid_sleep_hours_rejected(self):
        valid_df, errors = validate_csv(_make_df(sleep_hours="abc"))
        assert len(valid_df) == 0

    def test_sleep_hours_above_14_warning_not_rejected(self):
        valid_df, errors = validate_csv(_make_df(sleep_hours=15.0))
        assert len(valid_df) == 1   # Row still imported
        date_key = str(YESTERDAY)
        assert any("⚠️" in e for e in errors.get(date_key, []))

    def test_invalid_technique_becomes_none_with_warning(self):
        valid_df, errors = validate_csv(_make_df(technique="MAGIC"))
        assert len(valid_df) == 1
        assert valid_df.iloc[0]["technique"] == "NONE"

    def test_was_lucid_coercion(self):
        for truthy in ["Y", "yes", "True", "1"]:
            valid_df, _ = validate_csv(_make_df(was_lucid=truthy))
            assert valid_df.iloc[0]["was_lucid"] == True

        for falsy in ["N", "no", "False", "0"]:
            valid_df, _ = validate_csv(_make_df(was_lucid=falsy))
            assert valid_df.iloc[0]["was_lucid"] == False

    def test_recall_quality_out_of_range_defaults_to_3(self):
        valid_df, errors = validate_csv(_make_df(recall_quality=10))
        assert len(valid_df) == 1
        assert valid_df.iloc[0]["recall_quality"] == 3

    def test_multiple_valid_rows(self):
        df = pd.DataFrame({
            "date":           [str(YESTERDAY), str(TWO_AGO)],
            "sleep_hours":    [7.0, 8.0],
            "technique":      ["MILD", "WILD"],
            "was_lucid":      ["N", "Y"],
            "recall_quality": [3, 4],
        })
        valid_df, errors = validate_csv(df)
        assert len(valid_df) == 2

    def test_template_is_valid_csv(self):
        """The generated template should itself pass validation (1 sample row)."""
        import io
        template = generate_csv_template()
        df = pd.read_csv(io.StringIO(template))
        # Override sample date to be in the past
        df["date"] = str(YESTERDAY)
        valid_df, errors = validate_csv(df)
        hard_errors = {k: v for k, v in errors.items()
                       if any(not e.startswith("⚠️") for e in v)}
        assert len(hard_errors) == 0


# ── Import Service ────────────────────────────────────────────────────────────

class TestImportService:

    def _wizard_df(self, n_days=14, lucid_on_day=5):
        dates = [str(TODAY - timedelta(days=i)) for i in range(1, n_days + 1)]
        return pd.DataFrame({
            "date":           dates,
            "sleep_hours":    [7.5] * n_days,
            "technique":      ["MILD"] * n_days,
            "was_lucid":      [i == lucid_on_day for i in range(n_days)],
            "recall_quality": [3] * n_days,
            "sleep_quality":  [3] * n_days,
            "stress_level":   [2] * n_days,
            "wbtb_used":      [False] * n_days,
            "notes":          [""] * n_days,
        })

    def test_wizard_import_creates_sleep_entries(self, db, demo_user):
        wizard_df = self._wizard_df(n_days=14)
        audit, errors = import_from_wizard(db, demo_user.id, wizard_df)
        assert audit.rows_accepted == 14
        assert audit.status == "completed"

    def test_wizard_import_no_db_duplicates(self, db, demo_user):
        wizard_df = self._wizard_df(n_days=7)
        audit1, _ = import_from_wizard(db, demo_user.id, wizard_df)
        db.flush()
        # Re-import same dates → should all be rejected as duplicates
        audit2, errors = import_from_wizard(db, demo_user.id, wizard_df)
        assert audit2.rows_accepted == 0

    def test_get_existing_dates(self, db, demo_user):
        from services.entry_service import create_sleep_entry
        from schemas.sleep_schema import SleepEntryCreate
        create_sleep_entry(
            db, demo_user.id,
            SleepEntryCreate(entry_date=YESTERDAY, sleep_duration_hours=7.0)
        )
        db.flush()
        existing = get_existing_dates(db, demo_user.id)
        assert YESTERDAY in existing
