"""
database/connection.py
----------------------
SQLAlchemy engine, session factory, and declarative base.

Design decisions:
- Engine is created once at module load time (singleton pattern).
- get_db() yields a session and guarantees cleanup via try/finally —
  safe to use in both service calls and future FastAPI dependency injection.
- pgvector extension is registered on the engine so the VECTOR column
  type works transparently with SQLAlchemy models.
"""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from pgvector.sqlalchemy import Vector  # noqa: F401 — registers Vector type

from config.settings import settings


# ── Engine ────────────────────────────────────────────────────────────────────
print("=" * 80)
print("DATABASE_URL from settings:", settings.database_url)

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,       # Test connections before using from pool
    pool_size=5,              # Keep 5 connections warm
    max_overflow=10,          # Allow up to 10 extra connections under load
    echo=settings.debug,      # Log SQL in development only
)

print("SQLAlchemy Engine URL:", engine.url)
print("=" * 80)


# ── Enable pgvector extension on first connect ────────────────────────────────
@event.listens_for(engine, "connect")
def _enable_pgvector(dbapi_connection, connection_record):
    """Ensure the pgvector extension is available in the database."""
    cursor = dbapi_connection.cursor()
    cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    cursor.close()


# ── Session factory ───────────────────────────────────────────────────────────
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,   # Keep objects usable after commit
)


# ── Declarative base ──────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    """All ORM models inherit from this base."""
    pass


# ── Session context manager ───────────────────────────────────────────────────
@contextmanager
def get_db() -> Generator[Session, None, None]:
    """
    Provide a transactional scope around a series of operations.

    Usage:
        with get_db() as db:
            user = db.query(User).filter_by(id=user_id).first()

    Why contextmanager and not a plain function?
    - Ensures the session is always closed even if an exception occurs.
    - Compatible with both service layer (direct call) and FastAPI
      dependency injection (just replace with a yield-based generator).
    """
    db: Session = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_db_connection() -> bool:
    """
    Health-check helper. Returns True if the DB is reachable.
    Used by the Streamlit app startup to fail fast with a clear message.
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False