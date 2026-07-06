"""
frontend/pages/0_Onboarding.py
-------------------------------
Interactive, date-by-date logging wizard.

UX Improvements:
  - Select any specific day to log its data.
  - Dynamically choose how many dreams were recalled for that date (0 to 5).
  - Spawns dedicated text boxes for each dream narrative so they feed into vector embeddings.
  - Commits each day directly to the database immediately.
  - No forced 14-day tracking lock.
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import pandas as pd
from datetime import date, datetime, timedelta, timezone

from auth.middleware import require_auth
from database.connection import get_db
from services.user_service import mark_onboarding_complete
from services.import_service import import_rows
from config.constants import Technique

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Historical Logs · Lucid AI", layout="centered")

css_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

user_id = require_auth()
username = st.session_state.get("username", "Dreamer")

TECHNIQUE_OPTIONS = [t.value for t in Technique]

st.markdown(
    f"""
    <div style="text-align:center; padding: 2rem 0 1rem;">
        <div style="font-size: 4rem; margin-bottom: 0.5rem;">✦</div>
        <h1 style="font-family: var(--font-display); margin-bottom: 0.3rem;">
            Log Historical Data
        </h1>
        <p style="color: var(--text-secondary); font-size: 1.05rem;">
            Select a past date and input your sleep & dream data below.<br>
            Each entry you save helps your AI Coach understand your patterns better.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.divider()

# ── Date Picker ─────────────────────────────────────────────────────────────
target_date = st.date_input(
    "Select a date to log:",
    value=date.today() - timedelta(days=1),
    max_value=date.today()
)

# ── Sleep inputs ─────────────────────────────────────────────────────────────
st.markdown("#### Sleep Metrics")
col_sl1, col_sl2 = st.columns(2)
with col_sl1:
    sleep_hours = st.slider(
        "Hours of sleep",
        min_value=3.0, max_value=12.0,
        value=7.5,
        step=0.5,
    )
with col_sl2:
    sleep_quality = st.slider(
        "Sleep quality (1-5)",
        min_value=1, max_value=5,
        value=3,
    )

col_sl3, col_sl4 = st.columns(2)
with col_sl3:
    tech = st.selectbox(
        "Induction Technique used",
        options=TECHNIQUE_OPTIONS,
        index=TECHNIQUE_OPTIONS.index("MILD"),
    )
with col_sl4:
    wbtb = st.checkbox(
        "Used WBTB (Wake-Back-to-Bed)?",
        value=False,
    )

# ── Habit inputs ──────────────────────────────────────────────────────────────
st.markdown("#### Habits & Context")
col_hb1, col_hb2 = st.columns(2)
with col_hb1:
    stress = st.slider(
        "Stress level (1-5)",
        min_value=1, max_value=5,
        value=2,
    )
with col_hb2:
    exercise = st.checkbox(
        "Did you exercise on this day?",
        value=False,
    )

# ── Dreams recalled slider ────────────────────────────────────────────────────
st.markdown("#### 💭 Dreams Recalled")
num_dreams = st.number_input(
    "How many dreams did you recall on this morning?",
    min_value=0, max_value=5,
    value=1,
    step=1,
)

dreams_list = []
for i in range(num_dreams):
    st.markdown(f"##### Dream #{i+1}")
    
    d_col1, d_col2 = st.columns([1, 2])
    with d_col1:
        d_lucid = st.checkbox(
            "I became lucid",
            value=False,
            key=f"d_lucid_{i}",
        )
        d_recall = st.slider(
            "Recall quality (1-5)",
            min_value=1, max_value=5,
            value=3,
            key=f"d_recall_{i}",
        )
    with d_col2:
        d_text = st.text_area(
            "Describe the dream narrative (used for vector search embeddings):",
            value="",
            placeholder="e.g., I was floating over my childhood school...",
            key=f"d_text_{i}",
        )

    dreams_list.append({
        "is_lucid": d_lucid,
        "recall_quality": d_recall,
        "notes": d_text,
    })

st.divider()
col_btn1, col_btn2 = st.columns(2)

with col_btn1:
    if st.button("🚀 Go to Dashboard", use_container_width=True):
        with get_db() as db:
            mark_onboarding_complete(db, user_id)
        st.session_state["onboarding_completed"] = True
        st.switch_page("pages/1_Dashboard.py")

with col_btn2:
    if st.button("💾 Save Entry", type="primary", use_container_width=True):
        with st.spinner("Writing records to the database..."):
            try:
                clean_rows = []
                
                # If they logged 0 dreams, we still create one dummy row for sleep metrics
                if not dreams_list:
                    clean_rows.append({
                        "entry_date": target_date,
                        "sleep_hours": sleep_hours,
                        "sleep_quality": sleep_quality,
                        "technique": tech,
                        "was_lucid": False,
                        "recall_quality": 3,
                        "wbtb_used": wbtb,
                        "stress_level": stress,
                        "notes": None,
                    })
                else:
                    for dream in dreams_list:
                        clean_rows.append({
                            "entry_date": target_date,
                            "sleep_hours": sleep_hours,
                            "sleep_quality": sleep_quality,
                            "technique": tech,
                            "was_lucid": dream["is_lucid"],
                            "recall_quality": dream["recall_quality"],
                            "wbtb_used": wbtb,
                            "stress_level": stress,
                            "notes": dream["notes"].strip() or None,
                        })

                valid_df = pd.DataFrame(clean_rows)

                with get_db() as db:
                    # Direct write using import framework logic
                    import_rows(
                        db=db,
                        user_id=user_id,
                        valid_df=valid_df,
                        method="wizard",
                        all_errors={},
                        rows_submitted=len(valid_df),
                    )
                    mark_onboarding_complete(db, user_id)

                st.session_state["onboarding_completed"] = True
                st.success(f"Logs saved successfully for {target_date.strftime('%Y-%m-%d')}!")

            except Exception as exc:
                st.error(f"Failed to complete import: {exc}")
