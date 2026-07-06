"""
services/ml_service.py
-----------------------
Orchestration layer for all ML operations.

Responsibilities:
  1. Check the ML gate (≥14 entries required).
  2. Decide when to retrain (new data since last training).
  3. Train and persist the model via model_trainer.
  4. Run predictions via predictor.
  5. Run pattern detection via pattern_detector.
  6. Update UserMLModel audit record in the DB.

All Streamlit pages call this module — never ml/ modules directly.
This keeps pages thin and the ML logic centralised and testable.
"""

import uuid
from datetime import datetime, timezone, date, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from models.user_ml_model import UserMLModel
from models.sleep_entry import SleepEntry
from services.entry_service import count_entries
from ml.model_trainer import train_model, load_model, load_meta, model_exists
from ml.predictor import (
    predict_lucid_probability, get_optimal_conditions,
    compute_rolling_data, explain_prediction,
)
from ml.pattern_detector import detect_patterns
from config.settings import settings


# ── ML Gate ───────────────────────────────────────────────────────────────────

def is_ml_ready(db: Session, user_id: uuid.UUID) -> bool:
    """Return True if the user has enough data for ML."""
    return count_entries(db, user_id) >= settings.ml_min_entries_for_training


# ── Retraining logic ──────────────────────────────────────────────────────────

def _needs_retraining(db: Session, user_id: uuid.UUID) -> bool:
    """
    Decide if the model should be retrained.

    Rules:
      - No model exists → always train.
      - New sleep entries since last training → retrain.
      - Model is older than 7 days → retrain.
    """
    if not model_exists(user_id):
        return True

    meta = load_meta(user_id)
    if not meta:
        return True

    trained_at = datetime.fromisoformat(meta["trained_at"])
    age_days = (datetime.now(timezone.utc) - trained_at).days

    if age_days >= 7:
        return True

    # Check for new entries since training
    new_entries = (
        db.query(SleepEntry)
        .filter(
            SleepEntry.user_id == user_id,
            SleepEntry.created_at > trained_at,
        )
        .count()
    )
    return new_entries > 0


def _upsert_ml_record(
    db: Session,
    user_id: uuid.UUID,
    meta: dict,
    status: str,
    error_message: Optional[str] = None,
) -> None:
    """Create or update the UserMLModel audit record."""
    record = (
        db.query(UserMLModel)
        .filter(UserMLModel.user_id == user_id)
        .first()
    )
    if not record:
        record = UserMLModel(user_id=user_id)
        db.add(record)

    record.model_type      = "logistic_regression"
    record.model_path      = meta.get("model_path", "")
    record.feature_names   = meta.get("feature_names", [])
    record.training_samples = meta.get("n_samples", 0)
    record.cv_auc_score    = meta.get("cv_auc_mean")
    record.last_trained_at = datetime.now(timezone.utc)
    record.status          = status
    record.error_message   = error_message
    db.flush()


# ── Main orchestration ────────────────────────────────────────────────────────

def get_or_train_model(
    db: Session,
    user_id: uuid.UUID,
) -> tuple[bool, Optional[dict], Optional[str]]:
    """
    Return the current model, training it if necessary.

    Returns:
        (success: bool, meta: dict | None, error: str | None)
    """
    if not is_ml_ready(db, user_id):
        remaining = settings.ml_min_entries_for_training - count_entries(db, user_id)
        return False, None, f"Need {remaining} more days of data to unlock ML coaching."

    if _needs_retraining(db, user_id):
        try:
            meta = train_model(db, user_id, window_days=settings.ml_training_window_days)
            _upsert_ml_record(db, user_id, meta, status="trained")
            return True, meta, None
        except ValueError as exc:
            _upsert_ml_record(db, user_id, {}, status="failed", error_message=str(exc))
            return False, None, str(exc)
        except Exception as exc:
            _upsert_ml_record(db, user_id, {}, status="error", error_message=str(exc))
            return False, None, f"Training error: {exc}"

    meta = load_meta(user_id)
    return True, meta, None


def get_tonight_prediction(
    db: Session,
    user_id: uuid.UUID,
    technique: str = "MILD",
    wbtb_used: bool = False,
    stress_level: int = 2,
    exercise_done: bool = False,
    meditation_done: bool = False,
    alcohol_consumed: bool = False,
    screen_time_mins: int = 30,
) -> dict:
    """
    Get tonight's lucid probability prediction + optimal conditions.

    Returns:
        {
            "success":          bool,
            "error":            str | None,
            "probability":      float | None,
            "optimal":          dict | None,
            "explanation":      str | None,
            "meta":             dict | None,
        }
    """
    success, meta, error = get_or_train_model(db, user_id)
    if not success:
        return {"success": False, "error": error}

    pipeline = load_model(user_id)
    if not pipeline:
        return {"success": False, "error": "Model file not found. Please retrain."}

    feature_names  = meta["feature_names"]
    rolling_data   = compute_rolling_data(db, user_id)

    # Override rolling defaults with user's tonight inputs
    rolling_data.update({
        "technique":        technique,
        "wbtb_used":        wbtb_used,
        "stress_level":     stress_level,
        "exercise_done":    exercise_done,
        "meditation_done":  meditation_done,
        "alcohol_consumed": alcohol_consumed,
        "screen_time_mins": screen_time_mins,
    })

    probability = predict_lucid_probability(
        pipeline=pipeline,
        feature_names=feature_names,
        **{k: v for k, v in rolling_data.items()
           if k in ["sleep_hours", "sleep_quality", "technique", "wbtb_used",
                    "nap_taken", "stress_level", "exercise_done", "meditation_done",
                    "alcohol_consumed", "screen_time_mins", "meditation_mins",
                    "day_of_week", "days_since_lucid", "rolling_7d_lucid_rate",
                    "rolling_7d_avg_sleep", "rolling_7d_avg_quality"]},
    )

    # Optimal conditions sweep
    optimal = get_optimal_conditions(pipeline, feature_names, rolling_data)

    explanation = explain_prediction(
        probability=probability,
        technique=technique,
        wbtb_used=wbtb_used,
        top_features=meta.get("top_features", []),
    )

    return {
        "success":     True,
        "error":       None,
        "probability": probability,
        "optimal":     optimal,
        "explanation": explanation,
        "meta":        meta,
    }


def get_all_patterns(db: Session, user_id: uuid.UUID) -> dict:
    """
    Run the statistical pattern detector and return all insights.
    Works even if the ML model hasn't been trained yet.
    """
    return detect_patterns(db, user_id)


def get_model_info(db: Session, user_id: uuid.UUID) -> Optional[dict]:
    """Return metadata about the current trained model, or None."""
    record = (
        db.query(UserMLModel)
        .filter(UserMLModel.user_id == user_id)
        .first()
    )
    if not record:
        return None
    return {
        "model_type":       record.model_type,
        "last_trained_at":  record.last_trained_at,
        "training_samples": record.training_samples,
        "cv_auc_score":     record.cv_auc_score,
        "status":           record.status,
    }
