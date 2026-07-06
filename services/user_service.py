"""
services/user_service.py
------------------------
Business logic for user registration, login, and profile management.

Design rule: this module has no Streamlit imports.
It is pure Python — callable from Streamlit pages, tests, or a future API.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from auth.password import hash_password, verify_password
from auth.jwt_handler import create_access_token
from models.user import User


class UserAlreadyExistsError(Exception):
    """Raised when registering with an email or username that's taken."""
    pass


class InvalidCredentialsError(Exception):
    """Raised when login fails due to wrong email or password."""
    pass


class UserNotFoundError(Exception):
    """Raised when a requested user does not exist."""
    pass


# ── Registration ──────────────────────────────────────────────────────────────

def register_user(
    db: Session,
    email: str,
    username: str,
    password: str,
    timezone_str: str = "UTC",
) -> User:
    """
    Register a new user account.

    Args:
        db:           Active SQLAlchemy session.
        email:        User's email address (must be unique).
        username:     Display name (must be unique).
        password:     Plain-text password (hashed before storage).
        timezone_str: User's local timezone string (e.g., "Asia/Kolkata").

    Returns:
        The newly created User ORM object.

    Raises:
        UserAlreadyExistsError: If the email or username is already taken.
    """
    # Check uniqueness before hashing (fast fail)
    existing_email = db.query(User).filter(User.email == email.lower()).first()
    if existing_email:
        raise UserAlreadyExistsError(f"Email '{email}' is already registered.")

    existing_username = db.query(User).filter(User.username == username).first()
    if existing_username:
        raise UserAlreadyExistsError(f"Username '{username}' is already taken.")

    user = User(
        email=email.lower().strip(),
        username=username.strip(),
        password_hash=hash_password(password),
        timezone=timezone_str,
        onboarding_completed=False,
        streak_count=0,
    )
    db.add(user)
    db.flush()  # Write to DB within current transaction; get the UUID assigned
    return user


# ── Login ─────────────────────────────────────────────────────────────────────

def login_user(db: Session, email: str, password: str) -> tuple[User, str]:
    """
    Authenticate a user and return a JWT access token.

    Args:
        db:       Active SQLAlchemy session.
        email:    The user's email address.
        password: Plain-text password to verify.

    Returns:
        A tuple of (User object, JWT token string).

    Raises:
        InvalidCredentialsError: If email not found or password is wrong.
    """
    user = db.query(User).filter(User.email == email.lower().strip()).first()

    # Use the same error for both "not found" and "wrong password"
    # to prevent user enumeration attacks
    if not user or not verify_password(password, user.password_hash):
        raise InvalidCredentialsError("Invalid email or password.")

    # Update last active timestamp
    user.last_active_at = datetime.now(timezone.utc)

    token = create_access_token(user_id=user.id, username=user.username)
    return user, token


# ── Profile ───────────────────────────────────────────────────────────────────

def get_user_by_id(db: Session, user_id: uuid.UUID) -> User:
    """
    Fetch a user by their UUID.

    Raises:
        UserNotFoundError: If no user exists with this ID.
    """
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise UserNotFoundError(f"No user found with id={user_id}.")
    return user


def mark_onboarding_complete(db: Session, user_id: uuid.UUID) -> None:
    """
    Mark a user's onboarding as complete.
    Called after they finish the import wizard or choose to skip it.
    """
    user = get_user_by_id(db, user_id)
    user.onboarding_completed = True


def increment_streak(db: Session, user_id: uuid.UUID) -> int:
    """
    Increment the user's logging streak by 1 and return the new count.
    Called by entry_service after a successful daily log.
    """
    user = get_user_by_id(db, user_id)
    user.streak_count += 1
    return user.streak_count


def reset_streak(db: Session, user_id: uuid.UUID) -> None:
    """
    Reset the streak to 0. Called if a day is missed.
    """
    user = get_user_by_id(db, user_id)
    user.streak_count = 0


def update_user_profile(db: Session, user_id: uuid.UUID, updates: dict) -> User:
    """
    Update one or more profile fields on the user record.

    Args:
        db:      Active SQLAlchemy session.
        user_id: UUID of the user to update.
        updates: Dict of field_name → new_value pairs.
                 Allowed keys: display_name, bio, timezone, date_of_birth,
                               gender, height_cm, weight_kg, experience_level,
                               lucid_goals.

    Returns:
        The updated User object.
    """
    allowed = {
        "display_name", "bio", "timezone", "date_of_birth",
        "gender", "height_cm", "weight_kg", "experience_level", "lucid_goals",
    }
    user = get_user_by_id(db, user_id)
    for field, value in updates.items():
        if field in allowed:
            setattr(user, field, value)
    user.last_active_at = datetime.now(timezone.utc)
    return user

