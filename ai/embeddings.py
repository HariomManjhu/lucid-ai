"""
ai/embeddings.py
----------------
Generates vector representations of dream journal entries using Gemini.

Why vector embeddings?
- Capture semantic meaning: "dog" matches "puppy" or "canine" even if the words don't match.
- Support semantic search: users can query their dream journal using concepts rather than keyword matching.
- Identify recurring themes: clustering embeddings helps the ML and LLM detect repeating symbols.
"""

from ai.gemini_client import embed as gemini_embed, embed_query as gemini_embed_query
from config.constants import EMBEDDING_DIMENSION


def get_dream_embedding(text: str) -> list[float]:
    """
    Generate a 3072-dimensional document embedding for a dream narrative.

    Args:
        text: The raw dream description.

    Returns:
        List of 3072 floats.
    """
    if not text or not text.strip():
        # Return a zero vector if there is no text
        return [0.0] * EMBEDDING_DIMENSION
    return gemini_embed(text)


def get_query_embedding(query: str) -> list[float]:
    """
    Generate a 3072-dimensional query embedding for search.

    Args:
        query: The search query entered by the user.

    Returns:
        List of 3072 floats.
    """
    if not query or not query.strip():
        return [0.0] * EMBEDDING_DIMENSION
    return gemini_embed_query(query)
