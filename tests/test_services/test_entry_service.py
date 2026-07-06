"""
tests/test_services/test_entry_service.py
------------------------------------------
Unit tests for the entry service — sleep, dream, technique, habit, RC logs.
"""

import pytest
from datetime import date, timedelta

from services.entry_service import (
    create_sleep_entry, create_dream_entry, create_technique_log,
    upsert_habit_log, upsert_reality_check_log,
    get_sleep_entries, get_dream_entries,
    get_sleep_entry_for_date, count_entries,
    DuplicateEntryError, InvalidTechniqueError,
)
from schemas.sleep_schema import SleepEntryCreate
from schemas.dream_schema import (
    DreamEntryCreate, TechniqueLogCreate,
    HabitLogCreate, RealityCheckLogCreate,
)


TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)


# ── Sleep entries ─────────────────────────────────────────────────────────────

class TestSleepEntry:
    def _sleep_schema(self, entry_date=None):
        return SleepEntryCreate(
            entry_date=entry_date or TODAY,
            sleep_duration_hours=7.5,
            sleep_quality=4,
            wbtb_used=False,
        )

    def test_create_sleep_entry(self, db, demo_user):
        entry = create_sleep_entry(db, demo_user.id, self._sleep_schema())
        assert entry.id is not None
        assert entry.sleep_duration_hours == 7.5
        assert entry.user_id == demo_user.id

    def test_duplicate_date_raises(self, db, demo_user):
        create_sleep_entry(db, demo_user.id, self._sleep_schema())
        db.flush()
        with pytest.raises(DuplicateEntryError):
            create_sleep_entry(db, demo_user.id, self._sleep_schema())

    def test_different_dates_allowed(self, db, demo_user):
        e1 = create_sleep_entry(db, demo_user.id, self._sleep_schema(TODAY))
        e2 = create_sleep_entry(db, demo_user.id, self._sleep_schema(YESTERDAY))
        assert e1.id != e2.id

    def test_get_sleep_entries_ordered_newest_first(self, db, demo_user):
        create_sleep_entry(db, demo_user.id, self._sleep_schema(YESTERDAY))
        create_sleep_entry(db, demo_user.id, self._sleep_schema(TODAY))
        entries = get_sleep_entries(db, demo_user.id)
        assert entries[0].entry_date == TODAY
        assert entries[1].entry_date == YESTERDAY

    def test_count_entries(self, db, demo_user):
        assert count_entries(db, demo_user.id) == 0
        create_sleep_entry(db, demo_user.id, self._sleep_schema())
        assert count_entries(db, demo_user.id) == 1

    def test_duration_auto_computed(self, db, demo_user):
        """Schema should compute duration from bedtime + wake_time."""
        from datetime import datetime, timezone
        schema = SleepEntryCreate(
            entry_date=TODAY,
            bedtime=datetime(2024, 1, 1, 23, 0, tzinfo=timezone.utc),
            wake_time=datetime(2024, 1, 2, 7, 0, tzinfo=timezone.utc),
        )
        assert schema.sleep_duration_hours == 8.0


# ── Dream entries ─────────────────────────────────────────────────────────────

class TestDreamEntry:
    def _dream_schema(self, is_lucid=False):
        return DreamEntryCreate(
            entry_date=TODAY,
            journal_text="I was flying over mountains.",
            is_lucid=is_lucid,
            recall_quality=4,
        )

    def test_create_dream_entry(self, db, demo_user):
        entry = create_dream_entry(db, demo_user.id, self._dream_schema())
        assert entry.id is not None
        assert entry.is_lucid is False

    def test_lucid_dream_recorded(self, db, demo_user):
        entry = create_dream_entry(db, demo_user.id, self._dream_schema(is_lucid=True))
        assert entry.is_lucid is True

    def test_multiple_dreams_same_date_allowed(self, db, demo_user):
        """Unlike sleep, multiple dreams per night is valid."""
        e1 = create_dream_entry(db, demo_user.id, self._dream_schema())
        e2 = create_dream_entry(db, demo_user.id, self._dream_schema())
        assert e1.id != e2.id


# ── Technique logs ────────────────────────────────────────────────────────────

class TestTechniqueLog:
    def test_valid_technique(self, db, demo_user):
        schema = TechniqueLogCreate(technique_name="MILD", execution_quality=4, duration_mins=20)
        log = create_technique_log(db, demo_user.id, schema)
        assert log.technique_name == "MILD"

    def test_invalid_technique_raises(self, db, demo_user):
        schema = TechniqueLogCreate(technique_name="MAGIC_TRICK")
        with pytest.raises(InvalidTechniqueError):
            create_technique_log(db, demo_user.id, schema)


# ── Habit logs (upsert) ───────────────────────────────────────────────────────

class TestHabitLog:
    def _schema(self, stress=2):
        return HabitLogCreate(entry_date=TODAY, stress_level=stress, caffeine_intake="low")

    def test_create_habit_log(self, db, demo_user):
        log = upsert_habit_log(db, demo_user.id, self._schema())
        assert log.stress_level == 2

    def test_upsert_updates_existing(self, db, demo_user):
        log1 = upsert_habit_log(db, demo_user.id, self._schema(stress=2))
        db.flush()
        log2 = upsert_habit_log(db, demo_user.id, self._schema(stress=5))
        # Should be same row, updated value
        assert log1.id == log2.id
        assert log2.stress_level == 5
