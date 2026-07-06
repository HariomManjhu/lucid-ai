"""
ai/gemini_client.py
--------------------
Centralised Gemini API client with tiered model fallback.

All AI calls in the application go through this module.
Never call google.generativeai directly from services or pages.

Model tiers
-----------
COMPLEX tasks (dream analysis, coaching cards, weekly reports):
    1st try → gemini-2.5-flash-preview-05-20   (most capable)
    2nd try → gemini-2.0-flash                  (solid fallback)
    3rd try → gemini-2.5-flash                  (last resort)

SIMPLE tasks (summaries, one-liners, quick labels):
    1st try → gemini-2.5-flash-lite-preview-06-17  (fastest / best free-tier quota)
    2nd try → gemini-2.0-flash-lite                 (reliable fallback)

On each attempt the client catches:
  - google.api_core.exceptions.ResourceExhausted  → rate-limit / quota hit  → try next tier
  - google.api_core.exceptions.NotFound           → model not available for this key → try next tier
  - Any other exception                            → re-raised immediately (not a quota issue)

Embedding (never falls back — one model):
    gemini-embedding-001

Why centralise here?
- Single place to tune models, temperatures, retries.
- Services stay clean — they just call generate() or embed().
- Easy to mock in tests by patching this module.
"""

import logging
import time

import google.generativeai as genai
from google.api_core.exceptions import NotFound, ResourceExhausted
from google.generativeai.types import GenerationConfig
from typing import Optional

from config.settings import settings
from config.constants import GeminiTask

logger = logging.getLogger(__name__)

# ── Initialise SDK once at module load ────────────────────────────────────────
genai.configure(api_key=settings.gemini_api_key)


# ── Tier definitions ──────────────────────────────────────────────────────────

#: Models tried in order for complex tasks (analysis, coaching, reports).
COMPLEX_CHAIN: list[str] = [
    settings.gemini_complex_primary,    # gemini-2.5-flash-preview-05-20
    settings.gemini_complex_secondary,  # gemini-2.0-flash
    settings.gemini_complex_tertiary,   # gemini-2.5-flash
]

#: Models tried in order for simple tasks (summaries, labels, quick Q&A).
LITE_CHAIN: list[str] = [
    settings.gemini_lite_primary,       # gemini-2.5-flash-lite-preview-06-17
    settings.gemini_lite_secondary,     # gemini-2.0-flash-lite
]

#: Tasks routed to the COMPLEX chain.
COMPLEX_TASKS = {GeminiTask.DREAM_ANALYSIS, GeminiTask.WEEKLY_REPORT}

#: Tasks routed to the LITE chain.
LITE_TASKS = {GeminiTask.SIMPLE_QA}


def _chain_for(task: GeminiTask) -> list[str]:
    """Return the ordered model chain for a given task type."""
    if task in COMPLEX_TASKS:
        return COMPLEX_CHAIN
    if task in LITE_TASKS:
        return LITE_CHAIN
    # Default to lite for unknown tasks
    return LITE_CHAIN


class GeminiModelUnavailableError(RuntimeError):
    """Raised when every model in the fallback chain is exhausted or unavailable."""


# ── Public API ────────────────────────────────────────────────────────────────

def generate(
    prompt: str,
    task: GeminiTask,
    system_instruction: Optional[str] = None,
    temperature: float = 0.7,
    max_output_tokens: int = 2048,
) -> str:
    """
    Generate a text response from Gemini, with automatic tier fallback.

    The model chain is determined by `task`:
      DREAM_ANALYSIS / WEEKLY_REPORT → COMPLEX_CHAIN (3.5 flash → 3 flash → 2.5 flash)
      SIMPLE_QA                      → LITE_CHAIN    (2.5 flash lite → 2.0 flash lite)

    If a model returns RESOURCE_EXHAUSTED (quota/rate-limit) or NOT_FOUND
    (model not available for this API key), the next model in the chain is
    tried automatically. All retries are logged at WARNING level.

    Args:
        prompt:             The user-facing prompt / query.
        task:               Task type — determines which model chain is used.
        system_instruction: Optional system-level instruction (role / persona).
        temperature:        Sampling temperature (0 = deterministic, 1 = creative).
        max_output_tokens:  Caps response length to control cost.

    Returns:
        Generated text as a plain string.

    Raises:
        GeminiModelUnavailableError: If every model in the chain is exhausted/unavailable.
        google.api_core.exceptions.GoogleAPIError: On unexpected API failures.
    """
    chain = _chain_for(task)
    skippable = (ResourceExhausted, NotFound)
    last_error: Exception | None = None

    for model_name in chain:
        logger.debug("Gemini generate → model=%s  task=%s", model_name, task.value)
        model = genai.GenerativeModel(
            model_name=model_name,
            system_instruction=system_instruction,
            generation_config=GenerationConfig(
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            ),
        )
        try:
            response = model.generate_content(prompt)
            if model_name != chain[0]:
                logger.warning(
                    "Gemini fallback succeeded: used %s for task %s",
                    model_name, task.value,
                )
            return response.text

        except skippable as exc:
            logger.warning(
                "Gemini model %s unavailable (%s: %s) — trying next in chain.",
                model_name, type(exc).__name__, exc,
            )
            last_error = exc
            # Brief pause before hitting the next model to be polite to the API
            time.sleep(0.5)

    tried = " → ".join(chain)
    raise GeminiModelUnavailableError(
        f"Every model in the fallback chain was exhausted or unavailable for task '{task.value}'. "
        f"Chain tried: {tried}. "
        "Check your API quotas at https://aistudio.google.com/app/apikey"
    ) from last_error


def embed(text: str) -> list[float]:
    """
    Generate a vector embedding for a piece of text using gemini-embedding-001.

    Used for:
        - Dream journal semantic search
        - Recurring theme detection via nearest-neighbour queries

    Args:
        text: Raw text to embed (e.g., a dream journal entry).

    Returns:
        A list of floats representing the 3072-dimensional embedding vector.

    Note:
        gemini-embedding-001 produces 3072-dimensional vectors.
        The dream_embeddings table stores VECTOR(3072).
    """
    result = genai.embed_content(
        model=settings.gemini_embedding_model,
        content=text,
        task_type="retrieval_document",  # Optimised for storage + later retrieval
    )
    return result["embedding"]


def embed_query(text: str) -> list[float]:
    """
    Generate an embedding optimised for querying (not storage).

    Use this when searching for similar dreams — not when storing a new one.
    retrieval_query embeddings are tuned to match retrieval_document embeddings.
    """
    result = genai.embed_content(
        model=settings.gemini_embedding_model,
        content=text,
        task_type="retrieval_query",
    )
    return result["embedding"]
