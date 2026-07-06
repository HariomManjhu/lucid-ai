"""
frontend/pages/9_Profile.py
-----------------------------
User profile page — view and edit personal + physical info.

Sections:
  1. Account (username, email, timezone, display name)
  2. Physical (DOB, gender, height, weight)
  3. Lucid Dreaming (experience level, goals)
"""

import streamlit as st
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import pytz
from datetime import date

from auth.middleware import require_auth
from database.connection import get_db
from services.user_service import get_user_by_id, update_user_profile
from frontend.components.topnav import render_topnav

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(page_title="Profile · Lucid AI", layout="wide")

css_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

user_id = require_auth()
render_topnav(active_page="Profile")

# ── Load user ─────────────────────────────────────────────────────────────────
with get_db() as db:
    user = get_user_by_id(db, user_id)

if not user:
    st.error("Could not load your profile.")
    st.stop()

# ── Header ────────────────────────────────────────────────────────────────────
display_initial = (user.display_name or user.username or "?")[0].upper()
st.markdown(
    f"""
    <div class="page-header" style="justify-content:flex-start; gap:1.5rem;">
        <div class="profile-avatar">{display_initial}</div>
        <div>
            <h1 class="page-title">{user.display_name or user.username}</h1>
            <p class="page-subtitle">{user.email} · {user.streak_count} day streak</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ═════════════════════════════════════════════════════════════════════════════
# Common timezone list
# ═════════════════════════════════════════════════════════════════════════════
common_tz = ["Asia/Kolkata","UTC","US/Eastern","US/Pacific","Europe/London","Europe/Berlin","Asia/Tokyo","Australia/Sydney"]
all_tz = common_tz + [tz for tz in pytz.common_timezones if tz not in common_tz]

# ═════════════════════════════════════════════════════════════════════════════
# SECTION 1 — Account Info
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<div class="profile-card"><div class="profile-section-title">Account Info</div>', unsafe_allow_html=True)

with st.form("profile_account_form"):
    col1, col2 = st.columns(2)
    with col1:
        new_display_name = st.text_input("Display Name", value=user.display_name or "", placeholder=user.username)
        new_username     = st.text_input("Username", value=user.username, disabled=True, help="Username cannot be changed")
    with col2:
        new_email    = st.text_input("Email", value=user.email, disabled=True, help="Email cannot be changed here")
        tz_idx = all_tz.index(user.timezone) if user.timezone in all_tz else 0
        new_timezone = st.selectbox("Timezone", options=all_tz, index=tz_idx)

    new_bio = st.text_area("Bio", value=user.bio or "", placeholder="Tell your future self a little about you...", max_chars=500, height=90)

    save_account = st.form_submit_button("Save Account Info", type="primary", use_container_width=True)

st.markdown('</div>', unsafe_allow_html=True)

if save_account:
    with get_db() as db:
        update_user_profile(db, user_id, {
            "display_name": new_display_name.strip() or None,
            "bio": new_bio.strip() or None,
            "timezone": new_timezone,
        })
    st.success("Account info updated!")

st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)

# ═════════════════════════════════════════════════════════════════════════════
# SECTION 2 — Physical Info
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<div class="profile-card"><div class="profile-section-title">Physical Info</div>', unsafe_allow_html=True)

with st.form("profile_physical_form"):
    col3, col4 = st.columns(2)
    with col3:
        dob_val = user.date_of_birth if user.date_of_birth else date(1995, 1, 1)
        new_dob = st.date_input("Date of Birth", value=dob_val, min_value=date(1920,1,1), max_value=date.today())
        new_gender = st.selectbox("Gender", options=["Prefer not to say","Male","Female","Non-binary","Other"],
            index=["Prefer not to say","Male","Female","Non-binary","Other"].index(user.gender or "Prefer not to say"))
    with col4:
        new_height = st.number_input("Height (cm)", min_value=50.0, max_value=250.0,
            value=float(user.height_cm or 170.0), step=0.5)
        new_weight = st.number_input("Weight (kg)", min_value=20.0, max_value=300.0,
            value=float(user.weight_kg or 70.0), step=0.5)

    save_physical = st.form_submit_button("Save Physical Info", type="primary", use_container_width=True)

st.markdown('</div>', unsafe_allow_html=True)

if save_physical:
    with get_db() as db:
        update_user_profile(db, user_id, {
            "date_of_birth": new_dob,
            "gender": new_gender,
            "height_cm": new_height,
            "weight_kg": new_weight,
        })
    st.success("Physical info updated!")

st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)

# ═════════════════════════════════════════════════════════════════════════════
# SECTION 3 — Lucid Dreaming Profile
# ═════════════════════════════════════════════════════════════════════════════
st.markdown('<div class="profile-card"><div class="profile-section-title">Lucid Dreaming Profile</div>', unsafe_allow_html=True)

exp_options = ["beginner", "intermediate", "experienced"]
exp_labels  = {"beginner":"Beginner — I rarely or never have lucid dreams",
               "intermediate":"Intermediate — I sometimes achieve lucidity",
               "experienced":"Experienced — I can reliably induce lucid dreams"}

with st.form("profile_lucid_form"):
    cur_exp = user.experience_level or "beginner"
    exp_idx = exp_options.index(cur_exp) if cur_exp in exp_options else 0
    new_experience = st.radio("Your experience level", options=exp_options,
        format_func=lambda x: exp_labels[x], index=exp_idx, horizontal=False)

    new_goals = st.text_area("Your lucid dreaming goals",
        value=user.lucid_goals or "",
        placeholder="e.g. I want to fly in my dreams, explore the universe, overcome sleep anxiety...",
        max_chars=500, height=100)

    save_lucid = st.form_submit_button("Save Lucid Profile", type="primary", use_container_width=True)

st.markdown('</div>', unsafe_allow_html=True)

if save_lucid:
    with get_db() as db:
        update_user_profile(db, user_id, {
            "experience_level": new_experience,
            "lucid_goals": new_goals.strip() or None,
        })
    st.success("Lucid dreaming profile updated!")

# ═════════════════════════════════════════════════════════════════════════════
# SECTION 4 — Stats summary (read-only)
# ═════════════════════════════════════════════════════════════════════════════
st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)
st.markdown('<div class="profile-card"><div class="profile-section-title">Your Stats</div>', unsafe_allow_html=True)

col_s1, col_s2, col_s3, col_s4 = st.columns(4)
with col_s1:
    st.metric("Streak", f"{user.streak_count} days")
with col_s2:
    joined_days = (date.today() - user.created_at.date()).days if user.created_at else 0
    st.metric("Days since joining", joined_days)
with col_s3:
    exp_display = {"beginner":"Beginner","intermediate":"Intermediate","experienced":"Experienced"}.get(user.experience_level or "beginner","—")
    st.metric("Level", exp_display)
with col_s4:
    if user.height_cm and user.weight_kg:
        bmi = round(user.weight_kg / ((user.height_cm/100)**2), 1)
        st.metric("BMI", bmi)
    else:
        st.metric("BMI", "—")

st.markdown('</div>', unsafe_allow_html=True)
