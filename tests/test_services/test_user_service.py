"""
tests/test_services/test_user_service.py
-----------------------------------------
Unit tests for user registration, login, and profile management.
Each test runs in an isolated transaction that is rolled back after completion.
"""

import pytest

from services.user_service import (
    register_user,
    login_user,
    get_user_by_id,
    mark_onboarding_complete,
    increment_streak,
    UserAlreadyExistsError,
    InvalidCredentialsError,
    UserNotFoundError,
)


# ── Registration ──────────────────────────────────────────────────────────────

class TestRegisterUser:
    def test_register_success(self, db):
        user = register_user(db, "alice@test.com", "alice", "password123")
        assert user.id is not None
        assert user.email == "alice@test.com"
        assert user.username == "alice"
        assert user.password_hash != "password123"   # must be hashed
        assert user.onboarding_completed is False
        assert user.streak_count == 0

    def test_register_normalises_email(self, db):
        user = register_user(db, "  BOB@TEST.COM  ", "bob", "password123")
        assert user.email == "bob@test.com"

    def test_register_duplicate_email_raises(self, db):
        register_user(db, "dupe@test.com", "user1", "password123")
        db.flush()
        with pytest.raises(UserAlreadyExistsError, match="already registered"):
            register_user(db, "dupe@test.com", "user2", "password123")

    def test_register_duplicate_username_raises(self, db):
        register_user(db, "one@test.com", "samename", "password123")
        db.flush()
        with pytest.raises(UserAlreadyExistsError, match="already taken"):
            register_user(db, "two@test.com", "samename", "password123")


# ── Login ─────────────────────────────────────────────────────────────────────

class TestLoginUser:
    def test_login_success_returns_token(self, db):
        register_user(db, "login@test.com", "loginuser", "correctpass")
        db.flush()

        user, token = login_user(db, "login@test.com", "correctpass")
        assert user.username == "loginuser"
        assert isinstance(token, str)
        assert len(token) > 20   # JWT is never this short

    def test_login_wrong_password_raises(self, db):
        register_user(db, "wp@test.com", "wpuser", "correctpass")
        db.flush()
        with pytest.raises(InvalidCredentialsError):
            login_user(db, "wp@test.com", "wrongpass")

    def test_login_unknown_email_raises(self, db):
        with pytest.raises(InvalidCredentialsError):
            login_user(db, "ghost@test.com", "anypass")

    def test_login_updates_last_active(self, db):
        register_user(db, "active@test.com", "activeuser", "pass1234")
        db.flush()
        user, _ = login_user(db, "active@test.com", "pass1234")
        assert user.last_active_at is not None


# ── Profile ───────────────────────────────────────────────────────────────────

class TestUserProfile:
    def test_get_user_by_id(self, db, demo_user):
        fetched = get_user_by_id(db, demo_user.id)
        assert fetched.id == demo_user.id

    def test_get_user_by_id_not_found(self, db):
        import uuid
        with pytest.raises(UserNotFoundError):
            get_user_by_id(db, uuid.uuid4())

    def test_mark_onboarding_complete(self, db, demo_user):
        assert demo_user.onboarding_completed is True   # fixture sets this to True
        mark_onboarding_complete(db, demo_user.id)
        assert demo_user.onboarding_completed is True

    def test_increment_streak(self, db, demo_user):
        initial = demo_user.streak_count
        new_count = increment_streak(db, demo_user.id)
        assert new_count == initial + 1
        assert demo_user.streak_count == initial + 1
