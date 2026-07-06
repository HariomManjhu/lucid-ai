"""
frontend/app.py
---------------
Streamlit application entry point.

This is the landing page — it handles login and signup.
After successful auth, users are redirected to the Dashboard.

Run with:
    streamlit run frontend/app.py
"""

import streamlit as st
import sys
import os

# ── Ensure project root is on the Python path ─────────────────────────────────
# Required when running `streamlit run frontend/app.py` from the project root
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from auth.middleware import get_current_user_id, get_current_username
from frontend.components.auth_forms import render_login_form, render_signup_form
from database.connection import check_db_connection

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Lucid AI — Your Dream Coach",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ── Load global CSS ───────────────────────────────────────────────────────────
css_path = os.path.join(os.path.dirname(__file__), "..", "assets", "style.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ── DB health check on startup ────────────────────────────────────────────────
if not check_db_connection():
    st.error(
        "Cannot connect to the database. "
        "Please check your DATABASE_URL in .env and ensure PostgreSQL is running."
    )
    st.stop()

import streamlit.components.v1 as components
from frontend.components.topnav import handle_logout_if_needed
handle_logout_if_needed()

current_user_id = get_current_user_id()

# ── Navbar ────────────────────────────────────────────────────────────────────
from frontend.components.topnav import render_topnav
render_topnav(active_page="Home")

# ── Hero section ──────────────────────────────────────────────────────────────
st.markdown(
    """
    <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 4rem 0 3rem 0; text-align: center;">
        <div style="display:inline-flex; align-items:center; justify-content:center; width:80px; height:80px; background:linear-gradient(135deg, var(--accent-purple), var(--accent-blue)); border-radius:50%; margin-bottom:1.5rem; font-size:2.5rem; box-shadow:0 10px 30px var(--glow);">
            ✦
        </div>
        <h1 style="font-size: 3.5rem; margin-bottom: 0.5rem; font-family:var(--font-display); font-weight:700; background:linear-gradient(135deg, var(--text-primary), var(--accent-teal)); -webkit-background-clip:text; -webkit-text-fill-color:transparent;">Master Your Dreams</h1>
        <p style="font-size: 1.25rem; color: var(--text-muted); max-width:600px; margin: 0 auto 2rem; line-height:1.6;">
            The world's most advanced AI-powered dream journal. Uncover hidden patterns in your sleep and learn to wake up inside your own mind.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Value props ───────────────────────────────────────────────────────────────
st.markdown(
    f"""
    <style>
    .value-prop-card {{
        background: var(--bg-card);
        padding: 1.5rem;
        border-radius: var(--radius-lg);
        border: 1px solid var(--border-subtle);
        text-align: center;
        height: 100%;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }}
    .value-prop-card:hover {{
        transform: translateY(-4px);
    }}
    .card-teal {{ box-shadow: 0 8px 24px rgba(46,204,113,0.1); }}
    .card-teal:hover {{ box-shadow: 0 12px 32px rgba(46,204,113,0.2); }}
    
    .card-purple {{ box-shadow: 0 8px 24px rgba(124,92,252,0.1); }}
    .card-purple:hover {{ box-shadow: 0 12px 32px rgba(124,92,252,0.2); }}
    
    .card-pink {{ box-shadow: 0 8px 24px rgba(240,98,146,0.1); }}
    .card-pink:hover {{ box-shadow: 0 12px 32px rgba(240,98,146,0.2); }}
    </style>
    <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:1.5rem; margin-bottom:3rem;">
        <a href="/Coaching_Card" target="_self" style="text-decoration:none;">
            <div class="value-prop-card card-teal">
                <h3 style="margin-bottom:0.5rem; font-size:1.1rem; color:var(--text-primary);">Personalized AI Coach</h3>
                <p style="font-size:0.9rem; color:var(--text-muted); margin:0;">Analyzes your journal using state-of-the-art ML to give tailored induction advice.</p>
            </div>
        </a>
        <a href="/Analytics" target="_self" style="text-decoration:none;">
            <div class="value-prop-card card-purple">
                <h3 style="margin-bottom:0.5rem; font-size:1.1rem; color:var(--text-primary);">Deep Analytics</h3>
                <p style="font-size:0.9rem; color:var(--text-muted); margin:0;">Track your lucid rate, pinpoint recurring dream signs, and optimize your sleep habits.</p>
            </div>
        </a>
        <a href="/Dream_Journal" target="_self" style="text-decoration:none;">
            <div class="value-prop-card card-pink">
                <h3 style="margin-bottom:0.5rem; font-size:1.1rem; color:var(--text-primary);">Smart Journaling</h3>
                <p style="font-size:0.9rem; color:var(--text-muted); margin:0;">Fast, dynamic logging for multiple dreams, reality checks, and WBTB techniques.</p>
            </div>
        </a>
    </div>
    """,
    unsafe_allow_html=True
)

st.markdown("<div style='height: 2rem;'></div>", unsafe_allow_html=True)

# ── Educational Section ───────────────────────────────────────────────────────
st.markdown(
    """
    <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap:2rem; margin-bottom:3rem; align-items: stretch;">
        <div style="background: var(--bg-card); padding: 2rem; border-radius: var(--radius-lg); border: 1px solid var(--border-subtle); box-shadow: 0 8px 24px rgba(0,0,0,0.04);">
            <h2 style="font-family: var(--font-display); font-size: 1.5rem; color: var(--accent-purple); margin-bottom: 1rem; display:flex; align-items:center; gap:0.5rem;">
                <span style="font-size:1.8rem;">✨</span> What is a Lucid Dream?
            </h2>
            <p style="color: var(--text-secondary); line-height: 1.7; font-size: 1.05rem; margin:0;">
                A <strong>lucid dream</strong> occurs when you suddenly realize you are dreaming while still fast asleep. This spark of awareness awakens your conscious mind within the dream state, transforming a passive nighttime movie into a fully vivid, immersive, and interactive reality where you are the director.
            </p>
        </div>
        <div style="background: var(--bg-card); padding: 2rem; border-radius: var(--radius-lg); border: 1px solid var(--border-subtle); box-shadow: 0 8px 24px rgba(0,0,0,0.04);">
            <h2 style="font-family: var(--font-display); font-size: 1.5rem; color: var(--accent-blue); margin-bottom: 1rem; display:flex; align-items:center; gap:0.5rem;">
                <span style="font-size:1.8rem;">🚀</span> What can you achieve?
            </h2>
            <p style="color: var(--text-secondary); line-height: 1.7; font-size: 1.05rem; margin:0;">
                Once lucid, the laws of physics no longer apply. You can <strong>fly through the cosmos</strong>, practice real-world skills in a perfect simulation, confront and overcome deep-rooted anxieties, or simply explore the boundless creativity of your subconscious. It is the ultimate playground for personal growth and adventure.
            </p>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

st.markdown("<div class='dream-separator'></div>", unsafe_allow_html=True)

# ── Auth Section ──────────────────────────────────────────────────────────────

if current_user_id is not None:
    st.markdown("<div style='text-align:center; margin-top:2rem;'>", unsafe_allow_html=True)
    st.page_link("pages/1_Dashboard.py", label="Go to Dashboard →")
    st.markdown("</div>", unsafe_allow_html=True)
else:
    st.markdown("<h2 id='get-started' style='text-align:center; font-family:var(--font-display); margin-bottom:2rem; scroll-margin-top: 100px;'>Get Started</h2>", unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        login_tab, signup_tab = st.tabs(["Log In", "Create Account"])

        with login_tab:
            success = render_login_form()
            if success:
                st.switch_page("pages/1_Dashboard.py")

        with signup_tab:
            success = render_signup_form()
            if success:
                st.switch_page("pages/0_Onboarding.py")
