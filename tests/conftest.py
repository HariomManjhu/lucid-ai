"""
tests/conftest.py
-----------------
Pytest fixtures shared across all test modules.

Strategy:
- Use a separate test database (lucid_ai_test) to never pollute dev data.
- Create all tables fresh before the session, drop after.
- Each test gets a fresh DB transaction that is rolled back — so tests
  are fully isolated without needing to truncate tables between runs.
"""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from database.connection import Base, get_db
from models import (  # noqa: F401 — import all models so Base.metadata is populated
    CoachingCard, DreamEmbedding, DreamEntry, HabitLog,
    ImportSession, RealityCheckLog, SleepEntry, TechniqueLog,
    User, UserMLModel,
)


# ── Test database URL ─────────────────────────────────────────────────────────
# Override in CI via environment variable TEST_DATABASE_URL
import os

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql://postgres:password@localhost:5432/lucid_ai_test",
)


# ── Session-scoped engine & tables ────────────────────────────────────────────
@pytest.fixture(scope="session")
def test_engine():
    """Create a test engine and all tables once per test session."""
    engine = create_engine(TEST_DATABASE_URL, echo=False)
    # Ensure pgvector extension exists in the test DB
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        conn.commit()
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


# ── Function-scoped session with rollback ─────────────────────────────────────
@pytest.fixture()
def db(test_engine):
    """
    Provides an isolated DB session per test.

    Each test runs inside a transaction that is rolled back after the test
    completes — no data persists between tests, no truncation needed.
    """
    connection = test_engine.connect()
    transaction = connection.begin()
    TestSession = sessionmaker(bind=connection, expire_on_commit=False)
    session = TestSession()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


# ── Convenience fixtures ──────────────────────────────────────────────────────
@pytest.fixture()
def demo_user(db) -> User:
    """A saved User instance available in tests."""
    user = User(
        email="test@lucidai.app",
        username="test_dreamer",
        password_hash="$2b$12$hashed",
        timezone="UTC",
        onboarding_completed=True,
    )
    db.add(user)
    db.flush()
    return user
