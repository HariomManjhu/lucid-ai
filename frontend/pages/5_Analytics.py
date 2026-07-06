"""
frontend/pages/5_Analytics.py
------------------------------
Deep analytics page with four tabbed sections:
  📊 Sleep     — duration trends, quality, weekday pattern, duration vs quality scatter
  🌙 Dreams    — lucid rate, recall quality, dream signs, calendar heatmap
  🧘 Technique — effectiveness comparison, execution quality breakdown
  🌿 Habits    — correlation between habits and sleep/lucid outcomes
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import pandas as pd

from auth.middleware import require_auth
from database.connection import get_db
from services.stats_service import (
    get_sleep_timeseries, get_dream_timeseries,
    get_technique_stats, get_habit_correlations, get_summary_stats,
)
from visualizations.sleep_charts import (
    sleep_duration_chart, sleep_quality_chart,
    weekday_sleep_chart, sleep_vs_quality_scatter,
)
from visualizations.dream_charts import (
    lucid_rate_chart, recall_quality_chart, emotional_tone_donut,
    technique_effectiveness_chart, dream_signs_chart, lucid_calendar_heatmap,
)
from frontend.components.topnav import render_topnav

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Analytics · Lucid AI", layout="wide")

css_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

user_id = require_auth()
render_topnav(active_page="Analytics")

# ── Header ─────────────────────────────────────────────────────────────────────
st.title("Analytics")
st.caption("Explore your sleep and dream patterns in depth. Updated daily as you log more data.")

# ── Time range selector ────────────────────────────────────────────────────────
st.divider()
time_range = st.slider(
    "Analysis window",
    min_value=1,
    max_value=60,
    value=30,
    format="Last %d days",
    key="analytics_range",
)

# ── Fetch data once ─────────────────────────────────────────────────────────────
with get_db() as db:
    sleep_series   = get_sleep_timeseries(db, user_id, days=time_range)
    dream_series   = get_dream_timeseries(db, user_id, days=time_range)
    technique_stats = get_technique_stats(db, user_id)
    habit_corr     = get_habit_correlations(db, user_id)
    stats          = get_summary_stats(db, user_id)

if stats["days_logged"] == 0:
    st.info(
        "No data to analyze yet. "
        "Start logging your sleep and dreams, or import past data."
    )
    st.page_link("pages/7_Import_Data.py", label="Import Past Data")
    st.stop()

st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# Tabs
# ══════════════════════════════════════════════════════════════════════════════
tab_sleep, tab_dreams, tab_technique, tab_habits = st.tabs([
    "Sleep", "Dreams", "Technique", "Habits"
])

# ─────────────────────────────────────────────────────────────────────────────
# TAB 1 — Sleep
# ─────────────────────────────────────────────────────────────────────────────
with tab_sleep:
    # Summary row
    sleep_vals = [s["sleep_hours"] for s in sleep_series if s.get("sleep_hours")]
    qual_vals  = [s["sleep_quality"] for s in sleep_series if s.get("sleep_quality")]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Avg Duration",  f"{sum(sleep_vals)/len(sleep_vals):.1f}h" if sleep_vals else "—")
    m2.metric("Avg Quality",   f"{sum(qual_vals)/len(qual_vals):.1f}/5"  if qual_vals  else "—")
    m3.metric("Nights < 6h",   sum(1 for v in sleep_vals if v < 6))
    m4.metric("Nights > 9h",   sum(1 for v in sleep_vals if v > 9))

    st.divider()

    # Charts
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(sleep_duration_chart(sleep_series),    use_container_width=True, config={"displayModeBar": False})
        st.plotly_chart(weekday_sleep_chart(sleep_series),     use_container_width=True, config={"displayModeBar": False})
    with col2:
        st.plotly_chart(sleep_quality_chart(sleep_series),     use_container_width=True, config={"displayModeBar": False})
        st.plotly_chart(sleep_vs_quality_scatter(sleep_series),use_container_width=True, config={"displayModeBar": False})

    # Raw data table (collapsed)
    with st.expander("Raw sleep data"):
        if sleep_series:
            df = pd.DataFrame(sleep_series)
            st.dataframe(df.sort_values("date", ascending=False), use_container_width=True, hide_index=True)
        else:
            st.caption("No data in this range.")

# ─────────────────────────────────────────────────────────────────────────────
# TAB 2 — Dreams
# ─────────────────────────────────────────────────────────────────────────────
with tab_dreams:
    all_dreams   = len(dream_series)
    lucid_dreams = sum(1 for d in dream_series if d.get("is_lucid"))
    recall_vals  = [d["recall_quality"] for d in dream_series if d.get("recall_quality")]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Dreams Logged",  all_dreams)
    m2.metric("Lucid Dreams",   lucid_dreams)
    m3.metric("Lucid Rate",     f"{lucid_dreams/all_dreams*100:.0f}%" if all_dreams else "—")
    m4.metric("Avg Recall",     f"{sum(recall_vals)/len(recall_vals):.1f}/5" if recall_vals else "—")

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(lucid_rate_chart(dream_series),    use_container_width=True, config={"displayModeBar": False})
        st.plotly_chart(dream_signs_chart(dream_series),   use_container_width=True, config={"displayModeBar": False})
    with col2:
        st.plotly_chart(recall_quality_chart(dream_series),use_container_width=True, config={"displayModeBar": False})
        st.plotly_chart(emotional_tone_donut(dream_series),use_container_width=True, config={"displayModeBar": False})

    st.plotly_chart(lucid_calendar_heatmap(dream_series), use_container_width=True, config={"displayModeBar": False})

# ─────────────────────────────────────────────────────────────────────────────
# TAB 3 — Technique
# ─────────────────────────────────────────────────────────────────────────────
with tab_technique:
    if not technique_stats:
        st.info("No technique data yet. Log your nightly technique on the Sleep page.")
    else:
        best = max(technique_stats, key=lambda x: x["lucid_rate"])

        st.markdown(
            f"<div class='coaching-card'><h3>Your Best Technique: {best['technique']}</h3>"
            f"<p style='color:var(--text-secondary);'>Lucid rate of <strong>{best['lucid_rate']:.0f}%</strong> "
            f"over <strong>{best['uses']}</strong> uses.</p></div>",
            unsafe_allow_html=True,
        )

        st.plotly_chart(
            technique_effectiveness_chart(technique_stats),
            use_container_width=True,
            config={"displayModeBar": False},
        )

        st.divider()
        st.markdown("#### Technique Breakdown")
        df = pd.DataFrame(technique_stats)
        df["lucid_rate"] = df["lucid_rate"].apply(lambda x: f"{x:.0f}%")
        df["avg_quality"] = df["avg_quality"].apply(lambda x: f"{x:.1f}/5" if x else "—")
        df.columns = ["Technique", "Uses", "Lucid Rate", "Avg Execution Quality"]
        st.dataframe(df, use_container_width=True, hide_index=True)

# ─────────────────────────────────────────────────────────────────────────────
# TAB 4 — Habits
# ─────────────────────────────────────────────────────────────────────────────
with tab_habits:
    if not habit_corr:
        st.info("No habit data yet. Log your daily habits on the Sleep page.")
    else:
        st.markdown(
            "These correlations are based on **your own data** — not generic advice. "
            "They show whether habits are associated with better sleep quality or more lucid dreams."
        )
        st.caption("⚠️ Correlation ≠ causation. Use these as exploration prompts, not prescriptions.")
        st.divider()

        habit_labels = {
            "exercise_done":    ("Exercise",    "Did you exercise today?"),
            "meditation_done":  ("Meditation",  "Did you meditate today?"),
            "alcohol_consumed": ("Alcohol",     "Did you consume alcohol?"),
        }

        for field, (label, question) in habit_labels.items():
            corr = habit_corr.get(field, {})
            if not corr:
                continue

            yes_data = corr.get(True,  {"count": 0, "avg_quality": None, "lucid_rate": 0})
            no_data  = corr.get(False, {"count": 0, "avg_quality": None, "lucid_rate": 0})

            st.markdown(f"#### {label}")
            st.caption(question)

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("✅ Nights (Yes)",    yes_data["count"])
            c2.metric("❌ Nights (No)",     no_data["count"])

            yq = yes_data.get("avg_quality")
            nq = no_data.get("avg_quality")
            delta_q = f"{yq - nq:+.1f} vs no" if yq and nq else None
            c3.metric("Sleep Quality (Yes)", f"{yq:.1f}" if yq else "—", delta=delta_q)

            yl = yes_data.get("lucid_rate", 0)
            nl = no_data.get("lucid_rate", 0)
            delta_l = f"{yl - nl:+.1f}% vs no"
            c4.metric("Lucid Rate (Yes)", f"{yl:.0f}%", delta=delta_l)

            st.divider()
