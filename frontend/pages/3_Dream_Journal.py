"""
frontend/pages/3_Dream_Journal.py
----------------------------------
Dream journal — read-only history / search view.

Logging is now part of the unified Sleep & Dreams page (2_Log_Sleep.py).
This page shows your dream history and semantic search.
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from datetime import date

from auth.middleware import require_auth
from database.connection import get_db
from services.entry_service import get_dream_entries, get_lucid_dream_count
from frontend.components.topnav import render_topnav

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(page_title="Dream Journal · Lucid AI", layout="wide")

css_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ── Auth guard ────────────────────────────────────────────────────────────────
user_id = require_auth()
render_topnav(active_page="Dream Journal")

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="page-header">
        <div>
            <h1 class="page-title">Dream Journal</h1>
            <p class="page-subtitle">Your complete dream history. Log new dreams in <strong>Sleep & Dreams</strong>.</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.info(
    "To log a new dream, go to **Sleep & Dreams** in the sidebar — sleep and dreams are now logged together on one page."
)
st.divider()

# ── Dream history ─────────────────────────────────────────────────────────────
with get_db() as db:
    recent_dreams = get_dream_entries(db, user_id, limit=50)
    total_lucid = get_lucid_dream_count(db, user_id)

if not recent_dreams:
    st.info("No dream entries yet. Start logging to see your history here.")
else:
    m1, m2, m3 = st.columns(3)
    with m1:
        st.metric("Total Dreams", len(recent_dreams))
    with m2:
        st.metric("Total Lucid", total_lucid)
    with m3:
        lucid_pct = round(total_lucid / len(recent_dreams) * 100) if recent_dreams else 0
        st.metric("Lucid Rate", f"{lucid_pct}%")

    st.divider()

    # ── Search / filter ───────────────────────────────────────────────────────
    search_term = st.text_input(
        "🔍 Search dreams",
        placeholder="Type a theme, sign, or keyword...",
        key="dream_search",
    )

    for dream in recent_dreams:
        text = dream.journal_text or ""
        if search_term and search_term.lower() not in text.lower():
            continue

        lucid_badge = "**LUCID**" if dream.is_lucid else ""
        signs = ", ".join(dream.dream_signs_noted or []) or "—"

        with st.expander(
            f"{dream.entry_date} · {dream.emotional_tone or 'unknown tone'} {lucid_badge}",
            expanded=False,
        ):
            if text:
                st.markdown(text)
            else:
                st.caption("No narrative recorded.")

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Recall", f"{dream.recall_quality}/5" if dream.recall_quality else "—")
            with col2:
                st.metric("Lucid duration", f"{dream.lucid_duration_mins}m" if dream.lucid_duration_mins else "—")
            with col3:
                st.metric("Control", f"{dream.lucid_control_level}/5" if dream.lucid_control_level else "—")

            st.caption(f"**Dream signs:** {signs}")
