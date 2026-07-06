"""
ml/feature_engineering.py
--------------------------
Transforms raw ORM data into a feature matrix suitable for scikit-learn.

Design principles:
  - No data leakage: rolling features use only past rows (shift by 1).
  - All missing values are imputed with sensible defaults (not dropped).
  - One-hot encode technique names so the model is technique-aware.
  - Returns a pandas DataFrame so column names are preserved for
    model interpretability.

Feature set per night:
  Sleep:     sleep_hours, sleep_quality, wbtb_used, nap_taken
  Timing:    day_of_week, days_since_last_lucid
  Technique: one-hot per Technique enum value
  Habits:    stress_level, exercise_done, meditation_done,
             alcohol_consumed, screen_time_mins, meditation_mins
  Rolling:   rolling_7d_lucid_rate, rolling_7d_avg_sleep,
             rolling_7d_avg_quality  (all lagged — no leakage)

Target: is_lucid (0 / 1)
"""

import uuid
from datetime import date
from collections import defaultdict
from typing import Optional

import pandas as pd
import numpy as np
from sqlalchemy.orm import Session

from models.sleep_entry import SleepEntry
from models.dream_entry import DreamEntry
from models.technique_log import TechniqueLog
from models.habit_log import HabitLog
from config.constants import Technique

TECHNIQUE_VALUES = [t.value for t in Technique]


def build_feature_matrix(
    db: Session,
    user_id: uuid.UUID,
    window_days: int = 90,
) -> tuple[pd.DataFrame, pd.Series]:
    """
    Build the ML feature matrix for a user.

    Args:
        db:          Active SQLAlchemy session.
        user_id:     Target user.
        window_days: How many past days to include.

    Returns:
        (X, y) where:
            X  — DataFrame with one row per night, feature columns.
            y  — Series of binary labels (is_lucid: 0 or 1).
        Both are sorted chronologically.
    """
    # ── Raw data fetch ────────────────────────────────────────────────────────
    sleep_entries = (
        db.query(SleepEntry)
        .filter(SleepEntry.user_id == user_id)
        .order_by(SleepEntry.entry_date)
        .all()
    )
    dream_entries = (
        db.query(DreamEntry)
        .filter(DreamEntry.user_id == user_id)
        .all()
    )
    tech_logs = (
        db.query(TechniqueLog)
        .filter(TechniqueLog.user_id == user_id)
        .all()
    )
    habit_logs = (
        db.query(HabitLog)
        .filter(HabitLog.user_id == user_id)
        .all()
    )

    # ── Index by date ─────────────────────────────────────────────────────────
    # Any lucid dream that night = 1
    lucid_by_date: dict[date, int] = defaultdict(int)
    for d in dream_entries:
        if d.is_lucid:
            lucid_by_date[d.entry_date] = 1

    # Best technique per night (highest execution quality, else first)
    technique_by_sleep_id: dict[uuid.UUID, str] = {}
    for t in sorted(tech_logs, key=lambda x: x.execution_quality or 0, reverse=True):
        if t.sleep_entry_id and t.sleep_entry_id not in technique_by_sleep_id:
            technique_by_sleep_id[t.sleep_entry_id] = t.technique_name

    habit_by_date: dict[date, HabitLog] = {h.entry_date: h for h in habit_logs}

    # ── Build rows ────────────────────────────────────────────────────────────
    rows = []
    last_lucid_date: Optional[date] = None

    for entry in sleep_entries:
        d = entry.entry_date

        # Days since last lucid (capped at 30 to avoid outsized feature weight)
        if last_lucid_date is None:
            days_since_lucid = 30
        else:
            days_since_lucid = min((d - last_lucid_date).days, 30)

        habit = habit_by_date.get(d)
        technique = technique_by_sleep_id.get(entry.id, "NONE")

        row = {
            "entry_date":        d,
            # Sleep
            "sleep_hours":       entry.sleep_duration_hours or 7.0,
            "sleep_quality":     entry.sleep_quality or 3,
            "wbtb_used":         int(entry.wbtb_used),
            "nap_taken":         int(entry.nap_taken),
            # Timing
            "day_of_week":       d.weekday(),        # 0=Mon, 6=Sun
            "days_since_lucid":  days_since_lucid,
            # Technique (label — one-hot added later)
            "technique":         technique,
            # Habits
            "stress_level":      (habit.stress_level       if habit and habit.stress_level       else 3),
            "exercise_done":     int(habit.exercise_done   if habit and habit.exercise_done   is not None else 0),
            "meditation_done":   int(habit.meditation_done if habit and habit.meditation_done is not None else 0),
            "alcohol_consumed":  int(habit.alcohol_consumed if habit and habit.alcohol_consumed is not None else 0),
            "screen_time_mins":  (habit.screen_time_before_bed_mins if habit and habit.screen_time_before_bed_mins else 0),
            "meditation_mins":   (habit.meditation_duration_mins if habit and habit.meditation_duration_mins else 0),
            # Target
            "is_lucid":          lucid_by_date.get(d, 0),
        }
        rows.append(row)

        # Update last lucid tracker after building the row (no leakage)
        if lucid_by_date.get(d, 0):
            last_lucid_date = d

    if not rows:
        return pd.DataFrame(), pd.Series(dtype=int)

    df = pd.DataFrame(rows)

    # ── Rolling features (shift by 1 to prevent leakage) ─────────────────────
    df = df.sort_values("entry_date").reset_index(drop=True)

    df["rolling_7d_lucid_rate"] = (
        df["is_lucid"]
        .shift(1)                           # shift: can't use tonight's result
        .rolling(7, min_periods=1)
        .mean()
        .fillna(0.0)
    )
    df["rolling_7d_avg_sleep"] = (
        df["sleep_hours"]
        .shift(1)
        .rolling(7, min_periods=1)
        .mean()
        .fillna(df["sleep_hours"].mean())
    )
    df["rolling_7d_avg_quality"] = (
        df["sleep_quality"]
        .shift(1)
        .rolling(7, min_periods=1)
        .mean()
        .fillna(3.0)
    )

    # ── One-hot encode technique ───────────────────────────────────────────────
    for tech in TECHNIQUE_VALUES:
        df[f"technique_{tech}"] = (df["technique"] == tech).astype(int)

    # ── Drop non-feature columns ───────────────────────────────────────────────
    feature_cols = [c for c in df.columns if c not in ("entry_date", "technique", "is_lucid")]
    X = df[feature_cols].astype(float)
    y = df["is_lucid"].astype(int)

    return X, y


def get_feature_names(X: pd.DataFrame) -> list[str]:
    """Return the column names of the feature matrix."""
    return list(X.columns)


def build_tonight_vector(
    sleep_hours: float,
    sleep_quality: int,
    technique: str,
    wbtb_used: bool,
    nap_taken: bool,
    stress_level: int,
    exercise_done: bool,
    meditation_done: bool,
    alcohol_consumed: bool,
    screen_time_mins: int,
    meditation_mins: int,
    day_of_week: int,
    days_since_lucid: int,
    rolling_7d_lucid_rate: float,
    rolling_7d_avg_sleep: float,
    rolling_7d_avg_quality: float,
    feature_names: list[str],
) -> pd.DataFrame:
    """
    Build a single-row feature DataFrame for tonight's prediction.
    feature_names must match the column order the model was trained on.
    """
    row: dict[str, float] = {
        "sleep_hours":           sleep_hours,
        "sleep_quality":         float(sleep_quality),
        "wbtb_used":             float(wbtb_used),
        "nap_taken":             float(nap_taken),
        "day_of_week":           float(day_of_week),
        "days_since_lucid":      float(min(days_since_lucid, 30)),
        "stress_level":          float(stress_level),
        "exercise_done":         float(exercise_done),
        "meditation_done":       float(meditation_done),
        "alcohol_consumed":      float(alcohol_consumed),
        "screen_time_mins":      float(screen_time_mins),
        "meditation_mins":       float(meditation_mins),
        "rolling_7d_lucid_rate": rolling_7d_lucid_rate,
        "rolling_7d_avg_sleep":  rolling_7d_avg_sleep,
        "rolling_7d_avg_quality": rolling_7d_avg_quality,
    }
    # One-hot technique
    for tech in TECHNIQUE_VALUES:
        row[f"technique_{tech}"] = float(technique == tech)

    # Return in training column order
    df = pd.DataFrame([row])
    # Align to training feature names (fill any missing with 0)
    df = df.reindex(columns=feature_names, fill_value=0.0)
    return df
