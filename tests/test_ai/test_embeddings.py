"""
tests/test_ai/test_embeddings.py
--------------------------------
Unit tests for the vector embedding pipeline and semantic search operations.
Patches external calls to Gemini embeddings to use mock 3072-dimensional float lists.
"""

import pytest
from unittest.mock import patch
import uuid
from datetime import date

from ai.embeddings import get_dream_embedding, get_query_embedding
from config.constants import EMBEDDING_DIMENSION
from services.embedding_service import (
    InvalidEmbeddingDimensionError,
    generate_and_save_embedding,
    generate_embeddings_for_unembedded,
)
from services.entry_service import create_dream_entry
from schemas.dream_schema import DreamEntryCreate


MOCK_VECTOR = [0.1] * EMBEDDING_DIMENSION


# ── Wrapper Helper Tests ──────────────────────────────────────────────────────

class TestEmbeddingHelpers:

    @patch("ai.embeddings.gemini_embed")
    def test_get_dream_embedding(self, mock_embed):
        mock_embed.return_value = MOCK_VECTOR
        res = get_dream_embedding("Test narrative")
        assert res == MOCK_VECTOR
        assert len(res) == EMBEDDING_DIMENSION

    def test_empty_narrative_returns_zeros(self):
        res1 = get_dream_embedding("")
        res2 = get_dream_embedding("   ")
        assert res1 == [0.0] * EMBEDDING_DIMENSION
        assert res2 == [0.0] * EMBEDDING_DIMENSION


# ── Database Service Tests ────────────────────────────────────────────────────

class TestEmbeddingService:

    @patch("services.embedding_service.get_dream_embedding")
    def test_generate_and_save_embedding(self, mock_get_embed, db, demo_user):
        mock_get_embed.return_value = MOCK_VECTOR

        # Create dream entry
        dream = create_dream_entry(db, demo_user.id, DreamEntryCreate(
            entry_date=date.today(),
            journal_text="I was walking in a forest.",
            is_lucid=False,
            is_imported=True,  # skip synchronous auto-embed to isolate this test
        ))
        db.flush()

        # Save embedding
        emb = generate_and_save_embedding(db, dream.id)
        assert emb is not None
        assert emb.embedding == MOCK_VECTOR
        assert emb.dream_entry_id == dream.id
        assert emb.user_id == demo_user.id

    @patch("services.embedding_service.get_dream_embedding")
    def test_rejects_wrong_embedding_dimension(self, mock_get_embed, db, demo_user):
        mock_get_embed.return_value = [0.1] * 768

        dream = create_dream_entry(db, demo_user.id, DreamEntryCreate(
            entry_date=date.today(),
            journal_text="I was walking in a forest.",
            is_lucid=False,
            is_imported=True,
        ))
        db.flush()

        with pytest.raises(InvalidEmbeddingDimensionError, match="expected 3072"):
            generate_and_save_embedding(db, dream.id)

    @patch("services.embedding_service.get_dream_embedding")
    def test_generate_embeddings_for_unembedded(self, mock_get_embed, db, demo_user):
        mock_get_embed.return_value = MOCK_VECTOR

        # Create two dreams with is_imported=True (unembedded)
        d1 = create_dream_entry(db, demo_user.id, DreamEntryCreate(
            entry_date=date.today(),
            journal_text="Dream one",
            is_imported=True,
        ))
        d2 = create_dream_entry(db, demo_user.id, DreamEntryCreate(
            entry_date=date.today(),
            journal_text="Dream two",
            is_imported=True,
        ))
        db.flush()

        count = generate_embeddings_for_unembedded(db, demo_user.id)
        assert count == 2
