"""
frontend/components/sidebar.py
-------------------------------
Shared navigation sidebar rendered on every protected page.
Call render_sidebar() at the top of each page after require_auth().
"""

import streamlit as st
from auth.middleware import get_current_username, logout


def render_sidebar(active_page: str = "") -> None:
    """
    Render the main navigation sidebar.

    Args:
        active_page: Name of the current page (for visual highlight).
    """
    with st.sidebar:
        # ── Brand ─────────────────────────────────────────────────────────────
        st.markdown(
            "<h2 style='font-family: Space Grotesk, sans-serif; "
            "background: linear-gradient(135deg, #7c5cfc, #5b8fff); "
            "-webkit-background-clip: text; -webkit-text-fill-color: transparent; "
            "margin-bottom: 0;'>🌙 Lucid AI</h2>",
            unsafe_allow_html=True,
        )
        username = get_current_username()
        if username:
            st.caption(f"Signed in as **{username}**")

        st.divider()

        # ── Streak ────────────────────────────────────────────────────────────
        streak = st.session_state.get("streak_count", 0)
        if streak > 0:
            st.markdown(
                f"<span class='streak-badge'>🔥 {streak} day streak</span>",
                unsafe_allow_html=True,
            )
            st.markdown("")  # spacer

        # ── Navigation ────────────────────────────────────────────────────────
        st.markdown("**Navigate**")

        nav_items = [
            ("🏠", "Dashboard",      "pages/1_Dashboard.py"),
            ("🌙", "Log Sleep",      "pages/2_Log_Sleep.py"),
            ("📖", "Dream Journal",  "pages/3_Dream_Journal.py"),
            ("🧠", "Coaching Card",  "pages/4_Coaching_Card.py"),
            ("📊", "Analytics",      "pages/5_Analytics.py"),
            ("📥", "Import Data",    "pages/7_Import_Data.py"),
            ("⚙️", "Settings",       "pages/6_Settings.py"),
        ]

        for icon, label, page_path in nav_items:
            is_active = active_page.lower() == label.lower()
            if is_active:
                st.markdown(
                    f"<div style='background: rgba(124,92,252,0.15); "
                    f"border-left: 3px solid #7c5cfc; padding: 0.4rem 0.8rem; "
                    f"border-radius: 0 8px 8px 0; margin-bottom: 2px; font-weight: 600;'>"
                    f"{icon} {label}</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.page_link(page_path, label=f"{icon} {label}")

        st.divider()

        # ── Logout ────────────────────────────────────────────────────────────
        if st.button("← Log Out", use_container_width=True, key="sidebar_logout"):
            logout()
