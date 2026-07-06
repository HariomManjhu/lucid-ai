"""
frontend/pages/6_Settings.py
----------------------------
User Account and App Configuration Page.

Allows users to:
  1. View profile details and timezone.
  2. Perform model retraining triggers.
  3. Reset account streaks or mock database seeding (development helpers).
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import pytz
from datetime import datetime

from auth.middleware import require_auth
from database.connection import get_db
from models.user import User
from services.ml_service import get_or_train_model, get_model_info
from services.user_service import reset_streak
from frontend.components.topnav import render_topnav

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Settings · Lucid AI", page_icon="⚙️", layout="centered")

css_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ── Auth guard & sidebar ──────────────────────────────────────────────────────
user_id = require_auth()
render_topnav(active_page="Settings")

st.title("⚙️ App Settings")
st.caption("Manage your profile settings, timezone, and ML coaching models.")
st.divider()

# Fetch user details
with get_db() as db:
    user = db.query(User).filter(User.id == user_id).first()
    model_info = get_model_info(db, user_id)

if not user:
    st.error("User profile could not be loaded.")
    st.stop()

# ══════════════════════════════════════════════════════════════════════════════
# Section 1 — Profile Information
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("### Profile Details")

col1, col2 = st.columns(2)
with col1:
    st.text_input("Username", value=user.username, disabled=True)
    st.text_input("Email", value=user.email, disabled=True)

with col2:
    st.text_input("Timezone", value=user.timezone, disabled=True)
    st.text_input("Current Streak", value=f"{user.streak_count} days", disabled=True)

# ══════════════════════════════════════════════════════════════════════════════
# Section 2 — ML Model Configuration
# ══════════════════════════════════════════════════════════════════════════════
st.divider()
st.markdown("### Machine Learning Engine")
st.caption(
    "Lucid AI automatically trains a custom predictive model on your sleep and dream logs "
    "once you satisfy the 14-day data minimum."
)

if model_info:
    status_color = {
        "trained": "Trained",
        "failed": "Failed",
        "error": "Error",
        "pending": "Pending",
    }.get(model_info["status"], model_info["status"])

    st.markdown(f"**Model Status:** {status_color}")
    st.markdown(f"**Model Type:** `{model_info['model_type']}`")
    st.markdown(f"**Last Retrained:** {model_info['last_trained_at'].strftime('%b %d, %Y at %H:%M') if model_info['last_trained_at'] else 'Never'}")
    st.markdown(f"**Training Samples:** {model_info['training_samples']} nights")

    if model_info["cv_auc_score"] is not None:
        # Cross-validation AUC score
        st.metric(
            label="Model Accuracy (CV AUC)",
            value=f"{model_info['cv_auc_score']:.2f}",
            help=(
                "Area Under the ROC Curve. 1.0 is perfect prediction, "
                "0.5 is random guessing. High quality models are >= 0.70."
            ),
        )

    st.markdown("")  # spacer
    if st.button("Force Model Retraining", key="btn_force_retrain", type="primary"):
        with get_db() as db:
            with st.spinner("Retraining model on your fresh logs..."):
                success, meta, error = get_or_train_model(db, user_id)
                if success:
                    st.success("ML Model retrained successfully!")
                    st.rerun()
                else:
                    st.error(f"Retraining failed: {error}")
else:
    st.info(
        "No trained model found yet. Log at least 14 days of sleep and dream data "
        "or import historical logs to compile your first model."
    )

# ══════════════════════════════════════════════════════════════════════════════
# Section 3 — Developer Helpers
# ══════════════════════════════════════════════════════════════════════════════
st.divider()
st.markdown("### Developer & Sandbox Helpers")
st.caption("Convenience tools for testing and debugging.")

col_dev1, col_dev2 = st.columns(2)

with col_dev1:
    if st.button("Reset My Log Streak", key="btn_reset_streak", use_container_width=True):
        with get_db() as db:
            reset_streak(db, user_id)
            st.session_state["streak_count"] = 0
        st.success("Streak reset to 0.")
        st.rerun()

with col_dev2:
    if st.button("Seed Demo Database Logs", key="btn_seed_dev", use_container_width=True):
        st.warning("This will inject 30 days of mock sleep and dream entries for your user.")
        # Trigger seeding helper for this user ID
        from database.seed import seed_user_data
        with get_db() as db:
            with st.spinner("Seeding database..."):
                try:
                    seed_user_data(db, user_id)
                    st.success("Demo logs seeded successfully! Rerun the model to analyze them.")
                except Exception as exc:
                    st.error(f"Seeding failed: {exc}")
