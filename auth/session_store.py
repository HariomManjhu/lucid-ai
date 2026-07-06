"""
auth/session_store.py
---------------------
Small Streamlit-facing helpers for persisting the JWT across browser refreshes.
"""

from datetime import datetime, timedelta, timezone

import extra_streamlit_components as stx
import streamlit as st

from config.settings import settings


TOKEN_COOKIE_NAME = "lucid_ai_token"

def get_cookie_manager(key_suffix="manager"):
    return stx.CookieManager(key=f"auth_cookie_{key_suffix}")


def persist_auth_token(token: str) -> None:
    """Save the JWT in Streamlit state and a browser cookie."""
    st.session_state["token"] = token
    st.query_params["token"] = token

    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    )
    manager = get_cookie_manager("writer")
    manager.set(
        TOKEN_COOKIE_NAME,
        token,
        key="set_auth_token",
        path="/",
        expires_at=expires_at,
        same_site="lax",
    )


def load_auth_token() -> str | None:
    """Return the current JWT from session state, URL fallback, or cookie."""
    token: str | None = st.session_state.get("token")
    if token:
        return token

    if "token" in st.query_params:
        token = st.query_params.get("token")
    else:
        manager = get_cookie_manager("reader")
        token = manager.get(TOKEN_COOKIE_NAME)

    if token:
        st.session_state["token"] = token
    return token


def clear_auth_token() -> None:
    """Remove all persisted auth token copies."""
    st.session_state.pop("token", None)
    st.session_state.pop("username", None)
    st.session_state.pop("onboarding_completed", None)

    if "token" in st.query_params:
        del st.query_params["token"]

    manager = get_cookie_manager("deleter")
    try:
        manager.delete(TOKEN_COOKIE_NAME, key="delete_auth_token")
    except KeyError:
        pass
