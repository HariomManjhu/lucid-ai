"""
services/stats_service.py
--------------------------
Aggregate statistics computed from raw entry data.

These power the Dashboard metric cards, ML feature engineering,
and the Analytics page. All functions are pure Python — no Streamlit.

Design: compute everything from raw ORM objects (no custom SQL)
so the logic is readable, testable, and DB-agnostic.
"""

import uuid
from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from models.sleep_entry import SleepEntry
from models.dream_entry import DreamEntry
from models.technique_log import TechniqueLog
from models.habit_log import HabitLog
from services.entry_service import (
    get_sleep_entries, get_dream_entries, count_entries
)
from config.settings import settings


# ── Summary stats (Dashboard cards) ──────────────────────────────────────────

def get_summary_stats(db: Session, user_id: uuid.UUID) -> dict:
    """
    Compute the top-level KPI metrics shown on the Dashboard.

    Returns a dict with keys:
        avg_sleep_hours       float | None
        avg_sleep_quality     float | None
        lucid_rate_pct        float — rolling 30-day lucid %
        total_lucid           int
        total_dreams          int
        avg_recall_quality    float | None
        days_logged           int   — total unique sleep-entry dates
        streak_days           int   — consecutive days with an entry
        ml_ready              bool  — enough data for ML
        days_until_ml         int   — 0 if already ready
        best_technique        str | None
        most_common_tone      str | None
    """
    sleep_entries  = get_sleep_entries(db, user_id, limit=90)
    dream_entries  = get_dream_entries(db, user_id, limit=90)
    days_logged    = count_entries(db, user_id)
    ml_min         = settings.ml_min_entries_for_training

    # ── Sleep averages (last 30 days) ─────────────────────────────────────────
    cutoff_30 = date.today() - timedelta(days=30)
    recent_sleep = [e for e in sleep_entries if e.entry_date >= cutoff_30]

    durations = [e.sleep_duration_hours for e in recent_sleep if e.sleep_duration_hours]
    qualities  = [e.sleep_quality for e in recent_sleep if e.sleep_quality]

    avg_sleep   = round(sum(durations) / len(durations), 1) if durations else None
    avg_quality = round(sum(qualities) / len(qualities), 1) if qualities else None

    # ── Dream stats (last 30 days) ────────────────────────────────────────────
    recent_dreams = [e for e in dream_entries if e.entry_date >= cutoff_30]
    total_lucid   = sum(1 for e in dream_entries if e.is_lucid)
    lucid_recent  = sum(1 for e in recent_dreams if e.is_lucid)
    lucid_rate    = round(lucid_recent / len(recent_dreams) * 100, 1) if recent_dreams else 0.0

    recalls       = [e.recall_quality for e in recent_dreams if e.recall_quality]
    avg_recall    = round(sum(recalls) / len(recalls), 1) if recalls else None

    tones = [e.emotional_tone for e in recent_dreams if e.emotional_tone]
    most_common_tone = Counter(tones).most_common(1)[0][0] if tones else None

    # ── Best technique (highest lucid rate, min 3 uses) ──────────────────────
    best_technique = _compute_best_technique(db, user_id, dream_entries)

    # ── Streak ────────────────────────────────────────────────────────────────
    streak = _compute_streak(sleep_entries)

    return {
        "avg_sleep_hours":    avg_sleep,
        "avg_sleep_quality":  avg_quality,
        "lucid_rate_pct":     lucid_rate,
        "total_lucid":        total_lucid,
        "total_dreams":       len(dream_entries),
        "avg_recall_quality": avg_recall,
        "days_logged":        days_logged,
        "streak_days":        streak,
        "ml_ready":           days_logged >= ml_min,
        "days_until_ml":      max(0, ml_min - days_logged),
        "best_technique":     best_technique,
        "most_common_tone":   most_common_tone,
    }


def _compute_streak(sleep_entries: list) -> int:
    """Count consecutive days ending today or yesterday with a sleep entry."""
    logged_dates = {e.entry_date for e in sleep_entries}
    streak = 0
    check_date = date.today()

    # Accept today OR yesterday as the most recent entry
    if check_date not in logged_dates:
        check_date = check_date - timedelta(days=1)

    while check_date in logged_dates:
        streak += 1
        check_date -= timedelta(days=1)

    return streak


def _compute_best_technique(
    db: Session,
    user_id: uuid.UUID,
    dream_entries: list,
) -> Optional[str]:
    """
    Find the technique with the highest lucid success rate (min 3 uses).
    Matches technique logs to dream entries on sleep_entry_id.
    """
    tech_logs = (
        db.query(TechniqueLog)
        .filter(TechniqueLog.user_id == user_id)
        .all()
    )
    if not tech_logs:
        return None

    # Build sleep_entry_id → is_lucid map
    lucid_by_sleep = {}
    for d in dream_entries:
        if d.sleep_entry_id:
            lucid_by_sleep[d.sleep_entry_id] = (
                lucid_by_sleep.get(d.sleep_entry_id, False) or d.is_lucid
            )

    tech_success: dict[str, list[bool]] = defaultdict(list)
    for log in tech_logs:
        lucid = lucid_by_sleep.get(log.sleep_entry_id, False)
        tech_success[log.technique_name].append(lucid)

    # Filter to techniques with ≥ 3 uses
    candidates = {
        t: results for t, results in tech_success.items()
        if len(results) >= 3
    }
    if not candidates:
        return None

    return max(candidates, key=lambda t: sum(candidates[t]) / len(candidates[t]))


# ── Time-series data for charts ───────────────────────────────────────────────

def get_sleep_timeseries(
    db: Session,
    user_id: uuid.UUID,
    days: int = 30,
) -> list[dict]:
    """
    Return a list of dicts with sleep metrics per day, sorted oldest→newest.
    Used by Plotly chart functions.
    """
    entries = get_sleep_entries(db, user_id, limit=days)
    entries.sort(key=lambda e: e.entry_date)
    return [
        {
            "date":          str(e.entry_date),
            "sleep_hours":   e.sleep_duration_hours,
            "sleep_quality": e.sleep_quality,
            "wbtb_used":     e.wbtb_used,
        }
        for e in entries
    ]


def get_dream_timeseries(
    db: Session,
    user_id: uuid.UUID,
    days: int = 30,
) -> list[dict]:
    """Return dream metrics per day, sorted oldest→newest."""
    entries = get_dream_entries(db, user_id, limit=days)
    entries.sort(key=lambda e: e.entry_date)
    return [
        {
            "date":           str(e.entry_date),
            "is_lucid":       e.is_lucid,
            "recall_quality": e.recall_quality,
            "emotional_tone": e.emotional_tone,
            "dream_signs":    e.dream_signs_noted or [],
        }
        for e in entries
    ]


def get_technique_stats(
    db: Session,
    user_id: uuid.UUID,
) -> list[dict]:
    """
    Return per-technique stats: uses, lucid_rate, avg_execution_quality.
    """
    tech_logs = (
        db.query(TechniqueLog)
        .filter(TechniqueLog.user_id == user_id)
        .all()
    )
    dream_entries = get_dream_entries(db, user_id, limit=500)

    lucid_by_sleep = {}
    for d in dream_entries:
        if d.sleep_entry_id:
            lucid_by_sleep[d.sleep_entry_id] = (
                lucid_by_sleep.get(d.sleep_entry_id, False) or d.is_lucid
            )

    tech_data: dict[str, dict] = defaultdict(
        lambda: {"uses": 0, "lucid_count": 0, "quality_sum": 0, "quality_count": 0}
    )
    for log in tech_logs:
        t = log.technique_name
        tech_data[t]["uses"] += 1
        if lucid_by_sleep.get(log.sleep_entry_id, False):
            tech_data[t]["lucid_count"] += 1
        if log.execution_quality:
            tech_data[t]["quality_sum"]   += log.execution_quality
            tech_data[t]["quality_count"] += 1

    result = []
    for technique, data in tech_data.items():
        uses = data["uses"]
        result.append({
            "technique":         technique,
            "uses":              uses,
            "lucid_rate":        round(data["lucid_count"] / uses * 100, 1),
            "avg_quality":       round(data["quality_sum"] / data["quality_count"], 1)
                                 if data["quality_count"] else None,
        })

    return sorted(result, key=lambda x: x["lucid_rate"], reverse=True)


def get_habit_correlations(
    db: Session,
    user_id: uuid.UUID,
) -> dict:
    """
    Compute mean sleep quality and lucid rate split by habit binary (on/off).
    Used for the Analytics > Habits tab.
    """
    habits = (
        db.query(HabitLog)
        .filter(HabitLog.user_id == user_id)
        .all()
    )
    sleep_entries  = get_sleep_entries(db, user_id, limit=500)
    dream_entries  = get_dream_entries(db, user_id, limit=500)

    sleep_by_date  = {e.entry_date: e for e in sleep_entries}
    dream_by_date  = defaultdict(list)
    for d in dream_entries:
        dream_by_date[d.entry_date].append(d)

    correlations = {}
    for habit_field in ["exercise_done", "meditation_done", "alcohol_consumed"]:
        groups: dict[bool, list] = {True: [], False: []}
        for h in habits:
            val = getattr(h, habit_field, None)
            if val is None:
                continue
            sleep = sleep_by_date.get(h.entry_date)
            dreams = dream_by_date.get(h.entry_date, [])
            lucid  = any(d.is_lucid for d in dreams)
            quality = sleep.sleep_quality if sleep and sleep.sleep_quality else None
            groups[bool(val)].append({"quality": quality, "lucid": lucid})

        correlations[habit_field] = {}
        for flag, records in groups.items():
            qualities = [r["quality"] for r in records if r["quality"]]
            correlations[habit_field][flag] = {
                "count":       len(records),
                "avg_quality": round(sum(qualities)/len(qualities), 1) if qualities else None,
                "lucid_rate":  round(sum(1 for r in records if r["lucid"]) / len(records) * 100, 1)
                               if records else 0.0,
            }

    return correlations
