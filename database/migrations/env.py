"""
database/migrations/env.py
--------------------------
Alembic environment configuration.

Key customisations vs. the generated default:
1. DATABASE_URL is pulled from config.settings — no duplication in alembic.ini.
2. target_metadata points to Base.metadata so `alembic revision --autogenerate`
   can diff our ORM models against the live schema automatically.
3. pgvector extension is enabled before running migrations.
"""

import sys
import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool, text
from alembic import context

# ── Make project root importable ──────────────────────────────────────────────
# Needed when Alembic is run from the project root with `alembic upgrade head`
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from config.settings import settings
from database.connection import Base
import models  # noqa: F401 — registers all models on Base.metadata

# Alembic Config object
config = context.config

# Override sqlalchemy.url with our settings value (no need to edit alembic.ini)
config.set_main_option("sqlalchemy.url", settings.database_url)

# Set up Python logging from alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Target metadata for --autogenerate
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Emit migration SQL to stdout without a live DB connection."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live DB connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        # Ensure pgvector extension exists before any migration runs
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        connection.commit()

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,       # Detect column type changes
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
