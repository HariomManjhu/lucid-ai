"""
ml/predictor.py
----------------
Real-time inference using a user's trained model.

Provides:
  predict_lucid_probability() — tonight's P(lucid) given planned setup
  get_optimal_conditions()    — what conditions historically maximise P(lucid)
  explain_prediction()        — human-readable breakdown of why score is high/low

Design: all functions accept a pre-loaded pipeline + meta to avoid
re-loading from disk on every call. The service layer handles caching.
"""

import uuid
from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sqlalchemy.orm import Session

from ml.feature_engineering import build_tonight_vector, build_feature_matrix
from ml.model_trainer import load_model, load_meta
from models.dream_entry import DreamEntry
from models.sleep_entry import SleepEntry
from config.constants import Technique


TECHNIQUE_VALUES = [t.value for t in Technique if t.value != "NONE"]


def predict_lucid_probability(
    pipeline: Pipeline,
    feature_names: list[str],
    sleep_hours: float = 7.5,
    sleep_quality: int = 3,
    technique: str = "MILD",
    wbtb_used: bool = False,
    nap_taken: bool = False,
    stress_level: int = 2,
    exercise_done: bool = False,
    meditation_done: bool = False,
    alcohol_consumed: bool = False,
    screen_time_mins: int = 30,
    meditation_mins: int = 0,
    day_of_week: Optional[int] = None,
    days_since_lucid: int = 7,
    rolling_7d_lucid_rate: float = 0.15,
    rolling_7d_avg_sleep: float = 7.5,
    rolling_7d_avg_quality: float = 3.0,
) -> float:
    """
    Predict probability of lucid dreaming tonight.

    Returns:
        Float in [0, 1] — probability of lucid dreaming.
    """
    if day_of_week is None:
        day_of_week = date.today().weekday()

    X = build_tonight_vector(
        sleep_hours=sleep_hours,
        sleep_quality=sleep_quality,
        technique=technique,
        wbtb_used=wbtb_used,
        nap_taken=nap_taken,
        stress_level=stress_level,
        exercise_done=exercise_done,
        meditation_done=meditation_done,
        alcohol_consumed=alcohol_consumed,
        screen_time_mins=screen_time_mins,
        meditation_mins=meditation_mins,
        day_of_week=day_of_week,
        days_since_lucid=days_since_lucid,
        rolling_7d_lucid_rate=rolling_7d_lucid_rate,
        rolling_7d_avg_sleep=rolling_7d_avg_sleep,
        rolling_7d_avg_quality=rolling_7d_avg_quality,
        feature_names=feature_names,
    )

    proba = pipeline.predict_proba(X)[0]
    lucid_class_idx = list(pipeline.classes_).index(1)
    return round(float(proba[lucid_class_idx]), 3)


def get_optimal_conditions(
    pipeline: Pipeline,
    feature_names: list[str],
    user_rolling_data: dict,
) -> dict:
    """
    Find the technique and key conditions that maximise P(lucid) for this user.

    Sweeps over technique values and WBTB on/off, holding other conditions at
    the user's recent rolling averages.

    Returns:
        {
            "best_technique":     str,
            "best_probability":   float,
            "wbtb_recommended":   bool,
            "technique_ranking":  list[dict]  # all techniques ranked
        }
    """
    results = []
    for technique in TECHNIQUE_VALUES:
        for wbtb in [False, True]:
            # Exclude technique and wbtb_used from rolling data to prevent duplicate keyword arguments
            base_data = {k: v for k, v in user_rolling_data.items() if k not in ["technique", "wbtb_used"]}
            prob = predict_lucid_probability(
                pipeline=pipeline,
                feature_names=feature_names,
                technique=technique,
                wbtb_used=wbtb,
                **base_data,
            )
            results.append({
                "technique": technique,
                "wbtb":      wbtb,
                "probability": prob,
            })

    results.sort(key=lambda x: x["probability"], reverse=True)
    best = results[0]

    # Also rank techniques ignoring WBTB (take best of each)
    tech_best = {}
    for r in results:
        t = r["technique"]
        if t not in tech_best or r["probability"] > tech_best[t]["probability"]:
            tech_best[t] = r

    return {
        "best_technique":    best["technique"],
        "wbtb_recommended":  best["wbtb"],
        "best_probability":  best["probability"],
        "technique_ranking": sorted(tech_best.values(), key=lambda x: x["probability"], reverse=True),
    }


def compute_rolling_data(db: Session, user_id: uuid.UUID) -> dict:
    """
    Compute recent rolling averages to use as the baseline for predictions.
    """
    # Last 7 sleep entries
    entries = (
        db.query(SleepEntry)
        .filter(SleepEntry.user_id == user_id)
        .order_by(SleepEntry.entry_date.desc())
        .limit(7)
        .all()
    )
    # Last 7 dream entries
    dreams = (
        db.query(DreamEntry)
        .filter(DreamEntry.user_id == user_id)
        .order_by(DreamEntry.entry_date.desc())
        .limit(7)
        .all()
    )

    sleep_hours  = [e.sleep_duration_hours for e in entries if e.sleep_duration_hours]
    sleep_quals  = [e.sleep_quality for e in entries if e.sleep_quality]
    lucid_flags  = [int(d.is_lucid) for d in dreams]

    # Days since last lucid
    lucid_dates = sorted(
        (d.entry_date for d in dreams if d.is_lucid), reverse=True
    )
    days_since_lucid = (date.today() - lucid_dates[0]).days if lucid_dates else 14

    return {
        "rolling_7d_lucid_rate":   round(sum(lucid_flags) / len(lucid_flags), 3) if lucid_flags else 0.1,
        "rolling_7d_avg_sleep":    round(sum(sleep_hours) / len(sleep_hours), 1) if sleep_hours else 7.5,
        "rolling_7d_avg_quality":  round(sum(sleep_quals) / len(sleep_quals), 1) if sleep_quals else 3.0,
        "days_since_lucid":        days_since_lucid,
        "stress_level":            2,      # defaults — overridden by user input on Coaching Card page
        "exercise_done":           False,
        "meditation_done":         False,
        "alcohol_consumed":        False,
        "screen_time_mins":        30,
        "meditation_mins":         0,
        "nap_taken":               False,
        "sleep_hours":             round(sum(sleep_hours) / len(sleep_hours), 1) if sleep_hours else 7.5,
        "sleep_quality":           round(sum(sleep_quals) / len(sleep_quals)) if sleep_quals else 3,
    }


def explain_prediction(
    probability: float,
    technique: str,
    wbtb_used: bool,
    top_features: list[dict],
) -> str:
    """
    Generate a plain-English explanation of the prediction score.
    Used in the coaching card alongside the Gemini narrative.
    """
    level = (
        "very high" if probability >= 0.7 else
        "high"      if probability >= 0.5 else
        "moderate"  if probability >= 0.3 else
        "low"
    )

    lines = [
        f"Tonight's predicted lucid dream probability is **{probability*100:.0f}%** ({level}).",
        f"Your ML model recommends **{technique}**"
        + (" with WBTB." if wbtb_used else "."),
    ]

    # Top positive/negative drivers
    pos = [f["feature"].replace("_", " ").replace("technique ", "") for f in top_features if f["direction"] == "+"][:3]
    neg = [f["feature"].replace("_", " ").replace("technique ", "") for f in top_features if f["direction"] == "-"][:2]

    if pos:
        lines.append(f"Factors helping you: *{', '.join(pos)}*.")
    if neg:
        lines.append(f"Factors working against you: *{', '.join(neg)}*.")

    return "\n\n".join(lines)
