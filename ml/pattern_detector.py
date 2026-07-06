"""
ml/pattern_detector.py
-----------------------
Purely statistical pattern analysis — no ML model required.

Runs on ANY amount of data (even less than 14 days).
Results feed both the coaching card and the dashboard insights.

Patterns detected:
  plateau           — N days without a lucid dream (triggers alert)
  sleep_sweet_spot  — optimal sleep duration based on lucid vs non-lucid nights
  best_day_of_week  — which weekday has the highest lucid rate (≥3 samples)
  wbtb_uplift       — does WBTB correlate with more lucid dreams for this user?
  stress_impact     — high vs low stress nights comparison
  technique_ranking — ordered list of techniques by lucid rate
  recall_trend      — is recall quality improving or declining?
"""

import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

import pandas as pd
import numpy as np
from sqlalchemy.orm import Session

from models.sleep_entry import SleepEntry
from models.dream_entry import DreamEntry
from models.technique_log import TechniqueLog
from models.habit_log import HabitLog
from config.constants import PLATEAU_THRESHOLD_DAYS


# ── Main entry point ──────────────────────────────────────────────────────────

def detect_patterns(db: Session, user_id: uuid.UUID) -> dict:
    """
    Run all pattern detectors and return a unified insights dict.

    Returns:
        {
            "plateau":          PatternResult or None,
            "sleep_sweet_spot": PatternResult or None,
            "best_day":         PatternResult or None,
            "wbtb_uplift":      PatternResult or None,
            "stress_impact":    PatternResult or None,
            "technique_ranking":list[dict],
            "recall_trend":     PatternResult or None,
        }

    PatternResult = {"found": bool, "insight": str, "data": dict}
    """
    # ── Fetch ─────────────────────────────────────────────────────────────────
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

    # ── Index ─────────────────────────────────────────────────────────────────
    lucid_by_date: dict[date, bool] = {}
    recall_by_date: dict[date, int] = {}
    for d in dream_entries:
        lucid_by_date[d.entry_date] = lucid_by_date.get(d.entry_date, False) or d.is_lucid
        if d.recall_quality:
            recall_by_date[d.entry_date] = d.recall_quality

    tech_by_sleep: dict[uuid.UUID, str] = {}
    for t in tech_logs:
        if t.sleep_entry_id:
            tech_by_sleep[t.sleep_entry_id] = t.technique_name

    habit_by_date: dict[date, HabitLog] = {h.entry_date: h for h in habit_logs}

    return {
        "plateau":           _detect_plateau(lucid_by_date),
        "sleep_sweet_spot":  _detect_sleep_sweet_spot(sleep_entries, lucid_by_date),
        "best_day":          _detect_best_day(sleep_entries, lucid_by_date),
        "wbtb_uplift":       _detect_wbtb_uplift(sleep_entries, lucid_by_date),
        "stress_impact":     _detect_stress_impact(habit_by_date, lucid_by_date),
        "technique_ranking": _rank_techniques(sleep_entries, lucid_by_date, tech_by_sleep),
        "recall_trend":      _detect_recall_trend(recall_by_date),
    }


# ── Individual detectors ──────────────────────────────────────────────────────

def _pattern(found: bool, insight: str, data: dict) -> dict:
    return {"found": found, "insight": insight, "data": data}


def _detect_plateau(lucid_by_date: dict) -> dict:
    """Flag if the user hasn't had a lucid dream in PLATEAU_THRESHOLD_DAYS."""
    if not lucid_by_date:
        return _pattern(False, "Not enough data yet.", {})

    lucid_dates = sorted(d for d, v in lucid_by_date.items() if v)
    if not lucid_dates:
        days_since = (date.today() - min(lucid_by_date.keys())).days
        return _pattern(
            True,
            f"You haven't had a lucid dream yet. Keep logging — patterns take time to emerge.",
            {"days_since_lucid": days_since},
        )

    last_lucid = lucid_dates[-1]
    days_since  = (date.today() - last_lucid).days

    if days_since >= PLATEAU_THRESHOLD_DAYS:
        return _pattern(
            True,
            f"You haven't had a lucid dream in {days_since} days. "
            f"Consider trying a different technique or adding WBTB to break the plateau.",
            {"days_since_lucid": days_since, "last_lucid": str(last_lucid)},
        )

    return _pattern(
        False,
        f"Last lucid dream was {days_since} day{'s' if days_since != 1 else ''} ago. Keep going!",
        {"days_since_lucid": days_since, "last_lucid": str(last_lucid)},
    )


def _detect_sleep_sweet_spot(
    sleep_entries: list,
    lucid_by_date: dict,
) -> dict:
    """Find the sleep duration range associated with more lucid dreams."""
    if len(sleep_entries) < 10:
        return _pattern(False, "Need more data to find your sleep sweet spot.", {})

    lucid_hours = [
        e.sleep_duration_hours for e in sleep_entries
        if lucid_by_date.get(e.entry_date) and e.sleep_duration_hours
    ]
    non_lucid_hours = [
        e.sleep_duration_hours for e in sleep_entries
        if not lucid_by_date.get(e.entry_date) and e.sleep_duration_hours
    ]

    if not lucid_hours:
        return _pattern(False, "No lucid dreams recorded yet to find patterns.", {})

    lucid_avg     = round(float(np.mean(lucid_hours)), 1)
    non_lucid_avg = round(float(np.mean(non_lucid_hours)), 1) if non_lucid_hours else None

    diff = round(lucid_avg - (non_lucid_avg or lucid_avg), 1)
    direction = "more" if diff > 0 else "less"

    insight = (
        f"Your lucid dreams tend to happen after {lucid_avg}h of sleep"
        + (f" ({abs(diff):.1f}h {direction} than your non-lucid nights)." if non_lucid_avg else ".")
    )
    return _pattern(
        True,
        insight,
        {"lucid_avg_hours": lucid_avg, "non_lucid_avg_hours": non_lucid_avg},
    )


def _detect_best_day(
    sleep_entries: list,
    lucid_by_date: dict,
) -> dict:
    """Find which day of the week has the highest lucid rate (≥3 samples)."""
    DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    day_data: dict[int, list[bool]] = defaultdict(list)
    for e in sleep_entries:
        day_data[e.entry_date.weekday()].append(lucid_by_date.get(e.entry_date, False))

    candidates = {
        day: results
        for day, results in day_data.items()
        if len(results) >= 3
    }
    if not candidates:
        return _pattern(False, "Need more data to find your best day.", {})

    best_day = max(candidates, key=lambda d: sum(candidates[d]) / len(candidates[d]))
    best_rate = round(sum(candidates[best_day]) / len(candidates[best_day]) * 100, 1)

    return _pattern(
        best_rate > 0,
        f"Your best day for lucid dreaming is **{DAY_NAMES[best_day]}** "
        f"with a {best_rate:.0f}% success rate.",
        {
            "best_day": DAY_NAMES[best_day],
            "best_rate": best_rate,
            "all_days": {
                DAY_NAMES[d]: round(sum(r) / len(r) * 100, 1)
                for d, r in candidates.items()
            },
        },
    )


def _detect_wbtb_uplift(
    sleep_entries: list,
    lucid_by_date: dict,
) -> dict:
    """Compare lucid rates on WBTB vs non-WBTB nights (≥5 each)."""
    wbtb_results   = [lucid_by_date.get(e.entry_date, False) for e in sleep_entries if e.wbtb_used]
    no_wbtb_results = [lucid_by_date.get(e.entry_date, False) for e in sleep_entries if not e.wbtb_used]

    if len(wbtb_results) < 3 or len(no_wbtb_results) < 3:
        return _pattern(False, "Need more WBTB sessions to measure effectiveness.", {})

    wbtb_rate   = round(sum(wbtb_results)    / len(wbtb_results)    * 100, 1)
    no_wbtb_rate = round(sum(no_wbtb_results) / len(no_wbtb_results) * 100, 1)
    uplift = round(wbtb_rate - no_wbtb_rate, 1)

    if uplift > 10:
        insight = (
            f"WBTB works well for you! Your lucid rate is **{uplift:.0f}% higher** "
            f"on WBTB nights ({wbtb_rate:.0f}% vs {no_wbtb_rate:.0f}%)."
        )
    elif uplift < -5:
        insight = (
            f"Interestingly, WBTB doesn't seem to help you much "
            f"({wbtb_rate:.0f}% vs {no_wbtb_rate:.0f}% without it). "
            "Try a different approach like FILD or SSILD."
        )
    else:
        insight = (
            f"WBTB has a modest effect for you "
            f"({wbtb_rate:.0f}% lucid rate with, {no_wbtb_rate:.0f}% without)."
        )

    return _pattern(
        True, insight,
        {"wbtb_rate": wbtb_rate, "no_wbtb_rate": no_wbtb_rate, "uplift": uplift},
    )


def _detect_stress_impact(
    habit_by_date: dict,
    lucid_by_date: dict,
) -> dict:
    """Compare lucid rates on high-stress (4-5) vs low-stress (1-2) nights."""
    high_stress_lucid = []
    low_stress_lucid  = []

    for d, habit in habit_by_date.items():
        if habit.stress_level is None:
            continue
        lucid = lucid_by_date.get(d, False)
        if habit.stress_level >= 4:
            high_stress_lucid.append(lucid)
        elif habit.stress_level <= 2:
            low_stress_lucid.append(lucid)

    if len(high_stress_lucid) < 3 or len(low_stress_lucid) < 3:
        return _pattern(False, "Need more stress data to detect impact.", {})

    high_rate = round(sum(high_stress_lucid) / len(high_stress_lucid) * 100, 1)
    low_rate  = round(sum(low_stress_lucid)  / len(low_stress_lucid)  * 100, 1)
    diff = round(low_rate - high_rate, 1)

    if diff > 10:
        insight = (
            f"Stress significantly reduces your lucid dreaming. "
            f"On low-stress nights your lucid rate is **{diff:.0f}% higher** "
            f"({low_rate:.0f}% vs {high_rate:.0f}%)."
        )
    else:
        insight = (
            f"Stress has a modest impact on your lucid dreaming "
            f"(low-stress: {low_rate:.0f}%, high-stress: {high_rate:.0f}%)."
        )

    return _pattern(
        True, insight,
        {"low_stress_rate": low_rate, "high_stress_rate": high_rate, "diff": diff},
    )


def _rank_techniques(
    sleep_entries: list,
    lucid_by_date: dict,
    tech_by_sleep: dict,
) -> list[dict]:
    """Rank techniques by lucid rate (min 2 uses)."""
    tech_data: dict[str, list[bool]] = defaultdict(list)
    for entry in sleep_entries:
        tech = tech_by_sleep.get(entry.id, "NONE")
        tech_data[tech].append(lucid_by_date.get(entry.entry_date, False))

    result = []
    for tech, outcomes in tech_data.items():
        if tech == "NONE" or len(outcomes) < 2:
            continue
        result.append({
            "technique":   tech,
            "uses":        len(outcomes),
            "lucid_count": sum(outcomes),
            "lucid_rate":  round(sum(outcomes) / len(outcomes) * 100, 1),
        })

    return sorted(result, key=lambda x: x["lucid_rate"], reverse=True)


def _detect_recall_trend(recall_by_date: dict) -> dict:
    """Is dream recall improving or declining over the last 14 days vs previous 14?"""
    if len(recall_by_date) < 10:
        return _pattern(False, "Need more data to detect recall trends.", {})

    sorted_dates = sorted(recall_by_date.keys())
    split = len(sorted_dates) // 2

    first_half  = [recall_by_date[d] for d in sorted_dates[:split]]
    second_half = [recall_by_date[d] for d in sorted_dates[split:]]

    avg_first  = round(float(np.mean(first_half)),  1)
    avg_second = round(float(np.mean(second_half)), 1)
    change     = round(avg_second - avg_first, 1)

    if change >= 0.3:
        insight = f"Your dream recall is **improving** (↑{change:.1f} pts over your history). Great work!"
    elif change <= -0.3:
        insight = f"Your dream recall has **declined** ({change:.1f} pts). Try writing immediately after waking."
    else:
        insight = f"Your dream recall is **stable** at around {avg_second:.1f}/5."

    return _pattern(True, insight, {"recent_avg": avg_second, "earlier_avg": avg_first, "change": change})
