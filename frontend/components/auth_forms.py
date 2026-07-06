"""
frontend/components/auth_forms.py
----------------------------------
Reusable login and signup form components for Streamlit.

These are pure UI components — they call user_service for logic
and return results to the calling page, keeping pages thin.
"""

import streamlit as st
import pytz

from auth.jwt_handler import create_access_token
from auth.session_store import persist_auth_token
from database.connection import get_db
from services.user_service import (
    login_user,
    register_user,
    InvalidCredentialsError,
    UserAlreadyExistsError,
)


def render_login_form() -> bool:
    """
    Render the login form.

    Returns:
        True if login was successful (triggers page rerun by caller).
    """
    st.markdown("### 🔑 Welcome Back")
    st.markdown("Log in to your Lucid AI account.")
    st.divider()

    with st.form("login_form", clear_on_submit=False):
        email = st.text_input(
            "Email",
            placeholder="you@example.com",
            key="login_email",
        )
        password = st.text_input(
            "Password",
            type="password",
            placeholder="••••••••",
            key="login_password",
        )
        submitted = st.form_submit_button("Log In", use_container_width=True, type="primary")

    if submitted:
        if not email or not password:
            st.error("Please fill in both fields.")
            return False

        with st.spinner("Authenticating..."):
            try:
                with get_db() as db:
                    user, token = login_user(db, email=email, password=password)

                # Store token and username in session state
                persist_auth_token(token)
                st.session_state["username"] = user.username
                st.session_state["onboarding_completed"] = user.onboarding_completed

                st.success(f"Welcome back, **{user.username}**! 🌙")
                return True

            except InvalidCredentialsError:
                st.error("Invalid email or password. Please try again.")
            except Exception as exc:
                st.error(f"Something went wrong. Please try again. ({exc})")

    return False


def render_signup_form() -> bool:
    """
    Render the sign-up / registration form.

    Returns:
        True if registration was successful (triggers page rerun by caller).
    """
    st.markdown("### 🌙 Create Your Account")
    st.markdown("Start your personalized lucid dreaming journey.")
    st.divider()

    # Build timezone options (common ones first)
    common_timezones = [
        "Asia/Kolkata", "UTC", "US/Eastern", "US/Pacific",
        "Europe/London", "Europe/Berlin", "Asia/Tokyo", "Australia/Sydney",
    ]
    all_timezones = common_timezones + [
        tz for tz in pytz.common_timezones if tz not in common_timezones
    ]

    with st.form("signup_form", clear_on_submit=False):
        username = st.text_input(
            "Username",
            placeholder="dream_explorer",
            key="signup_username",
        )
        email = st.text_input(
            "Email",
            placeholder="you@example.com",
            key="signup_email",
        )
        password = st.text_input(
            "Password",
            type="password",
            placeholder="At least 8 characters",
            key="signup_password",
        )
        password_confirm = st.text_input(
            "Confirm Password",
            type="password",
            placeholder="Repeat your password",
            key="signup_password_confirm",
        )
        timezone_choice = st.selectbox(
            "Your Timezone",
            options=all_timezones,
            index=0,
            key="signup_timezone",
        )
        submitted = st.form_submit_button("Create Account", use_container_width=True, type="primary")

    if submitted:
        # ── Client-side validation ────────────────────────────────────────────
        errors = []
        if not username or len(username) < 3:
            errors.append("Username must be at least 3 characters.")
        if not email or "@" not in email:
            errors.append("Please enter a valid email address.")
        if not password or len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if password != password_confirm:
            errors.append("Passwords do not match.")

        if errors:
            for err in errors:
                st.error(err)
            return False

        with st.spinner("Creating your account..."):
            try:
                with get_db() as db:
                    user = register_user(
                        db,
                        email=email,
                        username=username,
                        password=password,
                        timezone_str=timezone_choice,
                    )

                token = create_access_token(user_id=user.id, username=user.username)
                persist_auth_token(token)
                st.session_state["username"] = user.username
                st.session_state["onboarding_completed"] = user.onboarding_completed

                st.success(f"Account created! Welcome, **{username}**! 🌙")
                return True

            except UserAlreadyExistsError as exc:
                st.error(str(exc))
            except Exception as exc:
                st.error(f"Registration failed. Please try again. ({exc})")

    return False
