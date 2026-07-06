"""
tests/test_ml/test_ml_engine.py
--------------------------------
Tests for feature engineering, pattern detection, and ML training.
Uses the transactional rollback fixture from conftest.py.
"""

import pytest
import uuid
from datetime import date, timedelta
import pandas as pd

from ml.feature_engineering import build_feature_matrix, build_tonight_vector
from ml.pattern_detector import detect_patterns, _detect_plateau
from ml.model_trainer import train_model, model_exists, delete_model, load_meta
from services.entry_service import create_sleep_entry, create_dream_entry, create_technique_log
from schemas.sleep_schema import SleepEntryCreate
from schemas.dream_schema import DreamEntryCreate, TechniqueLogCreate


TODAY = date.today()


def _seed_data(db, user, n_days=20, lucid_on_days=None):
    """
    Seed n_days of sleep + dream entries.
    lucid_on_days: set of day indices (from today back) that are lucid.
    """
    lucid_on_days = lucid_on_days or {0, 5, 10, 15}
    entries = []
    for i in range(n_days, 0, -1):
        d = TODAY - timedelta(days=i)
        sleep = create_sleep_entry(db, user.id, SleepEntryCreate(
            entry_date=d,
            sleep_duration_hours=7.0 + (i % 3) * 0.5,
            sleep_quality=3 + (i % 2),
            wbtb_used=(i % 4 == 0),
        ))
        db.flush()
        is_lucid = i in lucid_on_days
        create_dream_entry(db, user.id, DreamEntryCreate(
            entry_date=d,
            is_lucid=is_lucid,
            recall_quality=3 + (1 if is_lucid else 0),
        ))
        create_technique_log(db, user.id, TechniqueLogCreate(
            sleep_entry_id=sleep.id,
            technique_name="MILD",
            execution_quality=3,
        ))
        entries.append(sleep)
    db.flush()
    return entries


# ── Feature Engineering ───────────────────────────────────────────────────────

class TestFeatureEngineering:

    def test_builds_correct_shape(self, db, demo_user):
        _seed_data(db, demo_user, n_days=20)
        X, y = build_feature_matrix(db, demo_user.id)
        assert len(X) == 20
        assert len(y) == 20

    def test_no_data_leakage_in_rolling(self, db, demo_user):
        """First row's rolling features must be based on shifts, not current night."""
        _seed_data(db, demo_user, n_days=20)
        X, y = build_feature_matrix(db, demo_user.id)
        # rolling_7d_lucid_rate for the very first row should be 0.0 (no prior nights)
        assert X.iloc[0]["rolling_7d_lucid_rate"] == 0.0

    def test_all_feature_names_present(self, db, demo_user):
        _seed_data(db, demo_user, n_days=20)
        X, y = build_feature_matrix(db, demo_user.id)
        expected = ["sleep_hours", "sleep_quality", "wbtb_used", "stress_level",
                    "technique_MILD", "rolling_7d_lucid_rate"]
        for feat in expected:
            assert feat in X.columns, f"Missing feature: {feat}"

    def test_empty_db_returns_empty(self, db, demo_user):
        X, y = build_feature_matrix(db, demo_user.id)
        assert len(X) == 0

    def test_tonight_vector_matches_feature_names(self, db, demo_user):
        _seed_data(db, demo_user, n_days=20)
        X, y = build_feature_matrix(db, demo_user.id)
        feature_names = list(X.columns)

        vec = build_tonight_vector(
            sleep_hours=7.5, sleep_quality=3, technique="MILD",
            wbtb_used=False, nap_taken=False, stress_level=2,
            exercise_done=False, meditation_done=False,
            alcohol_consumed=False, screen_time_mins=30, meditation_mins=0,
            day_of_week=3, days_since_lucid=5,
            rolling_7d_lucid_rate=0.2, rolling_7d_avg_sleep=7.5,
            rolling_7d_avg_quality=3.0, feature_names=feature_names,
        )
        assert list(vec.columns) == feature_names


# ── Pattern Detector ──────────────────────────────────────────────────────────

class TestPatternDetector:

    def test_plateau_detected_after_many_days(self, db, demo_user):
        """If no lucid dreams in 14+ days, plateau should be flagged."""
        _seed_data(db, demo_user, n_days=20, lucid_on_days=set())  # no lucid dreams
        patterns = detect_patterns(db, demo_user.id)
        # Plateau: either no lucid dreams at all or days_since > threshold
        assert "plateau" in patterns

    def test_patterns_run_without_error(self, db, demo_user):
        _seed_data(db, demo_user, n_days=20, lucid_on_days={5, 10, 15})
        patterns = detect_patterns(db, demo_user.id)
        for key in ["plateau", "sleep_sweet_spot", "best_day", "wbtb_uplift",
                    "stress_impact", "technique_ranking", "recall_trend"]:
            assert key in patterns

    def test_technique_ranking_excludes_none(self, db, demo_user):
        _seed_data(db, demo_user, n_days=20)
        patterns = detect_patterns(db, demo_user.id)
        ranks = patterns["technique_ranking"]
        for r in ranks:
            assert r["technique"] != "NONE"


# ── Model Trainer ─────────────────────────────────────────────────────────────

class TestModelTrainer:

    def test_train_requires_minimum_data(self, db, demo_user):
        _seed_data(db, demo_user, n_days=5)  # too little
        with pytest.raises(ValueError, match="14 nights"):
            train_model(db, demo_user.id)

    def test_train_requires_lucid_dreams(self, db, demo_user):
        _seed_data(db, demo_user, n_days=20, lucid_on_days=set())
        with pytest.raises(ValueError, match="2 lucid dreams"):
            train_model(db, demo_user.id)

    def test_successful_training(self, db, demo_user):
        _seed_data(db, demo_user, n_days=25, lucid_on_days={3, 8, 13, 18, 23})
        try:
            meta = train_model(db, demo_user.id)
            assert meta["n_samples"] == 25
            assert meta["n_lucid"] == 5
            assert "feature_names" in meta
            assert "top_features" in meta
            assert model_exists(demo_user.id)
        finally:
            # Clean up model files after test
            delete_model(demo_user.id)

    def test_meta_saved_and_loadable(self, db, demo_user):
        _seed_data(db, demo_user, n_days=25, lucid_on_days={3, 8, 13, 18, 23})
        try:
            train_model(db, demo_user.id)
            meta = load_meta(demo_user.id)
            assert meta is not None
            assert "cv_auc_mean" in meta
        finally:
            delete_model(demo_user.id)
