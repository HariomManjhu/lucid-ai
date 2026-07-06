"""
frontend/pages/1_Dashboard.py
------------------------------
Main dashboard — the first page users see after login.

Layout:
  Row 1  →  4 KPI metric cards
  Row 2  →  ML status banner (coaching unlocked or progress bar)
  Row 3  →  Sleep duration chart (left) + Lucid rate chart (right)
  Row 4  →  Coaching card preview (stub — full in M6)
  Row 5  →  Quick-action buttons
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from datetime import date

from auth.middleware import require_auth
from database.connection import get_db
from services.stats_service import (
    get_summary_stats, get_sleep_timeseries, get_dream_timeseries,
)
from visualizations.sleep_charts import sleep_duration_chart, sleep_quality_chart
from visualizations.dream_charts import lucid_rate_chart, emotional_tone_donut
from frontend.components.topnav import render_topnav
from config.settings import settings

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Dashboard · Lucid AI",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded",
)

css_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ── Auth & sidebar ─────────────────────────────────────────────────────────────
user_id = require_auth()
render_topnav(active_page="Dashboard")

username = st.session_state.get("username", "Dreamer")

# ── Fetch all data ─────────────────────────────────────────────────────────────
with get_db() as db:
    stats        = get_summary_stats(db, user_id)
    sleep_series = get_sleep_timeseries(db, user_id, days=30)
    dream_series = get_dream_timeseries(db, user_id, days=30)

# ── Update session streak ──────────────────────────────────────────────────────
st.session_state["streak_count"] = stats["streak_days"]

# ══════════════════════════════════════════════════════════════════════════════
# Header
# ══════════════════════════════════════════════════════════════════════════════
greeting_hour = date.today().timetuple().tm_mon   # rough proxy
st.markdown(
    f"""
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
        <div>
            <h1 style="margin:0; font-family:var(--font-display);">
                Good to see you, {username}
            </h1>
            <p style="color:var(--text-secondary); margin:0;">{date.today().strftime("%A, %B %d %Y")}</p>
        </div>
        {'<span class="streak-badge">' + str(stats["streak_days"]) + ' day streak</span>'
          if stats["streak_days"] > 0 else ""}
    </div>
    """,
    unsafe_allow_html=True,
)
st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# Row 1 — KPI Cards
# ══════════════════════════════════════════════════════════════════════════════
c1, c2, c3, c4 = st.columns(4)

with c1:
    avg_sleep = stats["avg_sleep_hours"]
    delta_text = None
    if avg_sleep:
        delta_text = "On target" if 7 <= avg_sleep <= 9 else ("Too long" if avg_sleep > 9 else "Too short")
    st.metric(
        label="Avg Sleep (30d)",
        value=f"{avg_sleep:.1f}h" if avg_sleep else "—",
        delta=delta_text,
    )

with c2:
    st.metric(
        label="Lucid Rate (30d)",
        value=f"{stats['lucid_rate_pct']:.0f}%",
        delta=f"{stats['total_lucid']} total lucid dreams",
    )

with c3:
    st.metric(
        label="Days Logged",
        value=str(stats["days_logged"]),
        delta=f"{stats['streak_days']}d streak" if stats["streak_days"] > 0 else None,
    )

with c4:
    best = stats.get("best_technique")
    st.metric(
        label="Best Technique",
        value=best if best else "Need more data",
        delta="Highest lucid rate" if best else f"{stats['days_until_ml']}d to unlock",
    )

st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# Row 2 — ML Status Banner
# ══════════════════════════════════════════════════════════════════════════════
ml_min = settings.ml_min_entries_for_training

if stats["ml_ready"]:
    st.markdown(
        "<div class='coaching-card'>"
        "<h3>AI Coaching Active</h3>"
        "<p style='color:var(--text-secondary); margin:0;'>"
        "Your coach is analyzing your patterns. Visit the "
        "<strong>Coaching Card</strong> page for today's personalized recommendation."
        "</p>"
        "</div>",
        unsafe_allow_html=True,
    )
else:
    days_done = stats["days_logged"]
    pct = min(int(days_done / ml_min * 100), 100)
    st.markdown(
        f"""
        <div style="background:var(--bg-glass); border:1px solid var(--border);
        border-radius:var(--radius); padding:1.2rem; margin-bottom:2rem;">
            <h4 style="margin-top:0; color:var(--text-primary);">AI Coaching Unlock Progress</h4>
            <div style="display:flex; justify-content:space-between; margin-bottom:0.6rem;">
                <span style="font-weight:600;">Unlocking AI Coaching</span>
                <span style="color:#7c5cfc; font-weight:700;">{days_done}/{ml_min} days</span>
            </div>
            <div style="background:#1a1e35; border-radius:99px; height:8px; overflow:hidden;">
                <div style="background:linear-gradient(90deg,#7c5cfc,#5b8fff);
                width:{pct}%; height:100%; border-radius:99px; transition:width 0.5s ease;"></div>
            </div>
            <p style="color:#8892b0; font-size:0.85rem; margin:0.5rem 0 0;">
                Log <strong>{stats['days_until_ml']}</strong> more days or
                <a href='/7_Import_Data' style='color:#7c5cfc;'>import past data</a>
                to activate personalized AI coaching.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ══════════════════════════════════════════════════════════════════════════════
# Row 3 — Charts (2 columns)
# ══════════════════════════════════════════════════════════════════════════════
chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    st.plotly_chart(
        sleep_duration_chart(sleep_series),
        use_container_width=True,
        config={"displayModeBar": False},
    )

with chart_col2:
    st.plotly_chart(
        lucid_rate_chart(dream_series),
        use_container_width=True,
        config={"displayModeBar": False},
    )

# ══════════════════════════════════════════════════════════════════════════════
# Row 4 — Second chart row
# ══════════════════════════════════════════════════════════════════════════════
chart_col3, chart_col4 = st.columns(2)

with chart_col3:
    st.plotly_chart(
        sleep_quality_chart(sleep_series),
        use_container_width=True,
        config={"displayModeBar": False},
    )

with chart_col4:
    st.plotly_chart(
        emotional_tone_donut(dream_series),
        use_container_width=True,
        config={"displayModeBar": False},
    )

# ══════════════════════════════════════════════════════════════════════════════
# Row 5 — Quick actions
# ══════════════════════════════════════════════════════════════════════════════
st.divider()
st.markdown("### ⚡ Quick Actions")
qa1, qa2, qa3, qa4 = st.columns(4)

with qa1:
    st.page_link("pages/2_Log_Sleep.py",      label="😴 Log Tonight's Sleep", use_container_width=True)
with qa2:
    st.page_link("pages/3_Dream_Journal.py",  label="📖 Add Dream Entry",      use_container_width=True)
with qa3:
    st.page_link("pages/4_Coaching_Card.py",  label="🧠 Get AI Coaching",      use_container_width=True)
with qa4:
    st.page_link("pages/5_Analytics.py",      label="📊 Deep Analytics",        use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════════
# Empty state — no data yet
# ══════════════════════════════════════════════════════════════════════════════
if stats["days_logged"] == 0:
    st.divider()
    st.info(
        "📋 **You haven't logged any data yet.** "
        "Start by logging last night's sleep, or import past data to unlock AI coaching faster.",
        icon="🌙",
    )
    col_a, col_b = st.columns(2)
    with col_a:
        st.page_link("pages/2_Log_Sleep.py", label="😴 Log My First Sleep Entry", use_container_width=True)
    with col_b:
        st.page_link("pages/7_Import_Data.py", label="📥 Import Past Data", use_container_width=True)
