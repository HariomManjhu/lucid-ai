"""
auth/jwt_handler.py
--------------------
JWT token creation and verification.

Why JWT for Streamlit?
- Streamlit has no native session backend — we store the JWT in
  st.session_state and re-validate it on every page render.
- Stateless: the server doesn't need to store sessions; the token
  carries the user's identity and expiry itself.
- Future-proof: if we add a FastAPI layer, the same tokens work there.

Token payload:
    {
        "sub": "<user_uuid>",           # subject — user's UUID
        "username": "<username>",
        "exp": <unix_timestamp>,         # expiry
        "iat": <unix_timestamp>          # issued at
    }
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
import uuid

from jose import JWTError, jwt

from config.settings import settings


# ── Token creation ────────────────────────────────────────────────────────────

def create_access_token(user_id: uuid.UUID, username: str) -> str:
    """
    Create a signed JWT access token.

    Args:
        user_id:  The user's UUID (stored as string in the token payload).
        username: The user's display name (stored for convenience).

    Returns:
        A signed JWT string ready to store in st.session_state.
    """
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)

    payload = {
        "sub": str(user_id),
        "username": username,
        "iat": now,
        "exp": expire,
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


# ── Token verification ────────────────────────────────────────────────────────

class TokenError(Exception):
    """Raised when a token is invalid, expired, or tampered with."""
    pass


def decode_access_token(token: str) -> dict:
    """
    Decode and validate a JWT access token.

    Args:
        token: The raw JWT string from st.session_state.

    Returns:
        The decoded payload dict containing 'sub' (user_id) and 'username'.

    Raises:
        TokenError: If the token is expired, invalid, or tampered with.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except JWTError as exc:
        raise TokenError(f"Invalid or expired token: {exc}") from exc


def get_user_id_from_token(token: str) -> uuid.UUID:
    """
    Extract the user UUID from a valid JWT token.

    Convenience wrapper used by the middleware and service layer.

    Raises:
        TokenError: If the token is invalid.
        ValueError:  If 'sub' is missing from the payload.
    """
    payload = decode_access_token(token)
    sub = payload.get("sub")
    if not sub:
        raise TokenError("Token payload missing 'sub' field.")
    return uuid.UUID(sub)
