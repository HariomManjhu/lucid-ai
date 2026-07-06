"""
auth/middleware.py
------------------
Session guard for Streamlit pages.

How Streamlit auth works in this app:
1. User logs in → JWT stored in st.session_state["token"].
2. Every protected page calls require_auth() at the top.
3. require_auth() validates the token and returns the current user's ID.
4. If the token is missing or expired → st.stop() halts page rendering
   and redirects to the login page.

Usage (at the top of every protected Streamlit page):
    from auth.middleware import require_auth
    user_id = require_auth()
"""

import streamlit as st
import uuid

from auth.jwt_handler import TokenError, get_user_id_from_token, decode_access_token
from auth.session_store import clear_auth_token, load_auth_token, persist_auth_token


def require_auth() -> uuid.UUID:
    """
    Enforce authentication on a Streamlit page.

    Reads the JWT from st.session_state, validates it, and returns
    the authenticated user's UUID.

    If not authenticated, triggers Preview Mode:
    - Seeds the database with the Demo User if it doesn't exist.
    - Shows a warning banner.
    - Returns the DEMO_USER_ID.
    """
    token = load_auth_token()

    if not token:
        st.session_state["is_logged_in"] = False
        _redirect_to_login("Please log in to continue.")
        st.stop()

    st.session_state["is_logged_in"] = True

    try:
        user_id = get_user_id_from_token(token)
        # Ensure token is persisted for browser refreshes and page navigation.
        if st.query_params.get("token") != token:
            persist_auth_token(token)
        return user_id
    except TokenError:
        # Token is invalid or expired: clear it and force re-login.
        clear_auth_token()
        _redirect_to_login("Your session has expired. Please log in again.")
        st.stop()


def get_current_user_id() -> uuid.UUID | None:
    """
    Soft version of require_auth() — returns None instead of stopping.

    Use this when you want to check auth state without hard-redirecting,
    e.g., to conditionally show UI elements.
    """
    token = load_auth_token()
    if not token:
        st.session_state["is_logged_in"] = False
        return None
    try:
        user_id = get_user_id_from_token(token)
        if st.query_params.get("token") != token:
            persist_auth_token(token)
        st.session_state["is_logged_in"] = True
        return user_id
    except TokenError:
        clear_auth_token()
        st.session_state["is_logged_in"] = False
        return None


def get_current_username() -> str | None:
    """Return the logged-in user's username from session state."""
    token = load_auth_token()
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        if st.query_params.get("token") != token:
            persist_auth_token(token)
        return payload.get("username")
    except TokenError:
        clear_auth_token()
        return None


def logout() -> None:
    """
    Clear the session and trigger a page rerun.

    Call this from the sidebar logout button.
    """
    clear_auth_token()
    st.rerun()


def _redirect_to_login(message: str) -> None:
    """Show a message and switch to the login page."""
    st.warning(message, icon="🔒")
    st.page_link("app.py", label="Go to Login →")
