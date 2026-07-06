"""
services/embedding_service.py
------------------------------
Database operations for creating, updating, and querying dream embeddings.

Incorporates:
  1. Synchronous generation of embeddings for newly saved dream logs.
  2. Batch generation for imported/backfilled dreams.
  3. Cosine similarity query using pgvector for semantic search.
"""

import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from config.constants import EMBEDDING_DIMENSION
from models.dream_entry import DreamEntry
from models.dream_embedding import DreamEmbedding
from ai.embeddings import get_dream_embedding, get_query_embedding


class InvalidEmbeddingDimensionError(ValueError):
    """Raised when Gemini returns an embedding with an unexpected dimension."""


def validate_embedding_dimension(vector: list[float], *, context: str) -> None:
    """Ensure embeddings match the configured pgvector column dimension."""
    actual = len(vector)
    if actual != EMBEDDING_DIMENSION:
        raise InvalidEmbeddingDimensionError(
            f"{context} embedding has {actual} dimensions; expected "
            f"{EMBEDDING_DIMENSION} for gemini-embedding-001. "
            "Check the Gemini embedding model/configuration before saving."
        )


def generate_and_save_embedding(
    db: Session,
    dream_entry_id: uuid.UUID,
    force: bool = False,
) -> Optional[DreamEmbedding]:
    """
    Generate and persist a vector embedding for a dream entry.

    Args:
        db:             Active SQLAlchemy session.
        dream_entry_id: Target DreamEntry UUID.
        force:          If True, overwrite any existing embedding.

    Returns:
        The created/updated DreamEmbedding ORM model, or None if skipped (e.g. no text).
    """
    dream = db.query(DreamEntry).filter(DreamEntry.id == dream_entry_id).first()
    if not dream:
        return None

    # Skip if empty journal text (cannot embed empty string meaningfully)
    if not dream.journal_text or not dream.journal_text.strip():
        return None

    # Check cache
    existing = (
        db.query(DreamEmbedding)
        .filter(DreamEmbedding.dream_entry_id == dream_entry_id)
        .first()
    )
    if existing and not force:
        return existing

    # Generate vector via Gemini
    vector = get_dream_embedding(dream.journal_text)
    validate_embedding_dimension(vector, context="Dream document")

    if existing:
        try:
            existing.embedding = vector
            db.flush()
            return existing
        except SQLAlchemyError:
            db.rollback()
            raise

    embedding = DreamEmbedding(
        dream_entry_id=dream_entry_id,
        user_id=dream.user_id,
        embedding=vector,
        model_version="gemini-embedding-001",
    )
    try:
        db.add(embedding)
        db.flush()
        return embedding
    except SQLAlchemyError:
        db.rollback()
        raise


def generate_embeddings_for_unembedded(db: Session, user_id: uuid.UUID) -> int:
    """
    Find all dream entries for a user that do not have an embedding record
    and generate them in a batch. Used after onboarding/historical import.

    Returns:
        Number of embeddings generated.
    """
    # Find dreams with journal text but no embedding
    dreams = (
        db.query(DreamEntry)
        .outerjoin(DreamEmbedding, DreamEntry.id == DreamEmbedding.dream_entry_id)
        .filter(
            DreamEntry.user_id == user_id,
            DreamEntry.journal_text.isnot(None),
            DreamEntry.journal_text != "",
            DreamEmbedding.id.is_(None),
        )
        .all()
    )

    count = 0
    for d in dreams:
        generate_and_save_embedding(db, d.id)
        count += 1

    return count


def semantic_search_dreams(
    db: Session,
    user_id: uuid.UUID,
    query_text: str,
    limit: int = 5,
) -> list[tuple[DreamEntry, float]]:
    """
    Perform a semantic similarity search on a user's dream journal using pgvector.

    Cosine distance is used:
      - 0.0 means identical vector directions.
      - 1.0 means orthogonal.
      - 2.0 means opposite.
    Hence, smaller distance = higher similarity.

    Returns:
        List of tuples: (DreamEntry object, similarity_score)
        where similarity_score = 1.0 - cosine_distance.
        Sorted by score descending (most relevant first).
    """
    if not query_text or not query_text.strip():
        return []

    # Get query vector
    query_vector = get_query_embedding(query_text)
    validate_embedding_dimension(query_vector, context="Search query")

    # pgvector cosine_distance operator
    distance_expr = DreamEmbedding.embedding.cosine_distance(query_vector)

    # Perform select with join
    stmt = (
        select(DreamEntry, distance_expr)
        .join(DreamEmbedding, DreamEntry.id == DreamEmbedding.dream_entry_id)
        .filter(DreamEntry.user_id == user_id)
        .order_by(distance_expr.asc())
        .limit(limit)
    )

    results = db.execute(stmt).all()

    # Convert distance to similarity score: similarity = 1.0 - distance
    # Limit score to [0.0, 1.0] range
    matches = []
    for dream, distance in results:
        score = max(0.0, 1.0 - float(distance or 0.0))
        matches.append((dream, score))

    return matches
