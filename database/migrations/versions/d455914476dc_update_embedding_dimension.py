"""Update embedding dimension

Revision ID: d455914476dc
Revises: 3ef1dca54a67
Create Date: 2026-07-04 17:19:53.145522

"""
from typing import Sequence, Union

import pgvector.sqlalchemy
import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'd455914476dc'
down_revision: Union[str, Sequence[str], None] = '3ef1dca54a67'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Existing VECTOR(768) rows cannot be safely cast to VECTOR(3072).
    # Embeddings are derived cache data, so delete them and let the app
    # regenerate 3072-dimensional rows from dream_entries.journal_text.
    op.execute("DELETE FROM dream_embeddings")
    op.drop_column("dream_embeddings", "embedding")
    op.add_column(
        "dream_embeddings",
        sa.Column(
            "embedding",
            pgvector.sqlalchemy.vector.VECTOR(dim=3072),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Downgrading has the same dimensionality problem in reverse.
    op.execute("DELETE FROM dream_embeddings")
    op.drop_column("dream_embeddings", "embedding")
    op.add_column(
        "dream_embeddings",
        sa.Column(
            "embedding",
            pgvector.sqlalchemy.vector.VECTOR(dim=768),
            nullable=False,
        ),
    )
