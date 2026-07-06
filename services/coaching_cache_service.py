"""
services/coaching_cache_service.py
------------------------------------
Reusable caching service for AI-generated coaching content.

Cache types and their TTLs
--------------------------
  daily_tip             1 day   — Today's motivation / game plan (Tier 3)
  sleep_profile         7 days  — Sleep personality / archetype (Tier 2)
  monthly_analysis      7 days  — Long-term trend summary (Tier 2)
  habit_recommendations 7 days  — Personalised habit advice (Tier 2)

Cache validity logic
--------------------
  A cached entry is VALID if ALL of:
    1. A row exists for (user_id, cache_type)
    2. expires_at is in the future
    3. source_hash matches the current source data hash

  Any of these failing → regenerate and overwrite the row.

Usage example
-------------
  svc = CoachingCacheService(db)
  if svc.is_cache_valid(user_id, "sleep_profile", source_data):
      content = svc.get_cached(user_id, "sleep_profile")
  else:
      content = call_gemini(...)
      svc.save_cache(user_id, "sleep_profile", content, source_data, model_version)
"""

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from models.coaching_cache import CoachingCache


# ── TTL config ─────────────────────────────────────────────────────────────────
_TTL_DAYS: dict[str, int] = {
    "daily_tip": 1,
    "sleep_profile": 7,
    "monthly_analysis": 7,
    "habit_recommendations": 7,
}

_DEFAULT_TTL_DAYS = 7


def _ttl_for(cache_type: str) -> int:
    return _TTL_DAYS.get(cache_type, _DEFAULT_TTL_DAYS)


class CoachingCacheService:
    """
    Manages the coaching_cache table for semi-static AI-generated coaching content.

    All public methods accept a SQLAlchemy Session that is managed by the caller.
    """

    def __init__(self, db: Session) -> None:
        self._db = db

    # ── Public API ─────────────────────────────────────────────────────────────

    def compute_source_hash(self, source_data: dict) -> str:
        """
        Compute a stable SHA-256 hex digest of the source data dict.

        The dict is serialised to JSON with sorted keys so that key ordering
        never causes false cache misses.

        Args:
            source_data: Any JSON-serialisable dict representing the input data
                         that was/will be fed to the AI model.

        Returns:
            64-character hex string.
        """
        try:
            serialised = json.dumps(source_data, sort_keys=True, default=str)
        except (TypeError, ValueError):
            # Fallback: repr is ugly but won't crash
            serialised = repr(sorted(source_data.items()))
        return hashlib.sha256(serialised.encode()).hexdigest()

    def get_cached(self, user_id: uuid.UUID, cache_type: str) -> Optional[str]:
        """
        Return the cached content string if a row exists, regardless of validity.

        Callers should call is_cache_valid() first. This method does NOT check
        expiry or hash — it only checks existence.

        Returns:
            The generated_content string, or None if no row exists.
        """
        row = self._get_row(user_id, cache_type)
        return row.generated_content if row else None

    def is_cache_valid(
        self,
        user_id: uuid.UUID,
        cache_type: str,
        source_data: dict,
    ) -> bool:
        """
        Return True if the cached entry is fresh and the source data hasn't changed.

        Checks:
          1. Row exists
          2. expires_at is in the future
          3. source_hash matches current data

        Args:
            user_id:     The user's UUID.
            cache_type:  One of the defined cache type strings.
            source_data: The current source data dict to hash and compare.

        Returns:
            True if cache hit; False if miss or stale.
        """
        row = self._get_row(user_id, cache_type)
        if row is None:
            return False

        now = datetime.now(timezone.utc)

        # Check TTL
        if row.expires_at is not None and row.expires_at <= now:
            return False

        # Check data hash
        current_hash = self.compute_source_hash(source_data)
        if row.source_hash != current_hash:
            return False

        return True

    def save_cache(
        self,
        user_id: uuid.UUID,
        cache_type: str,
        content: str,
        source_data: dict,
        model_version: str = "unknown",
        ttl_days: Optional[int] = None,
    ) -> CoachingCache:
        """
        Upsert a cache entry. Overwrites any existing row for (user_id, cache_type).

        Args:
            user_id:       The user's UUID.
            cache_type:    Content category string.
            content:       AI-generated markdown content.
            source_data:   The data dict that was fed to the model (for hashing).
            model_version: The model name string (for auditability).
            ttl_days:      Override the default TTL for this cache_type.

        Returns:
            The saved CoachingCache ORM instance.
        """
        ttl = ttl_days if ttl_days is not None else _ttl_for(cache_type)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(days=ttl)
        source_hash = self.compute_source_hash(source_data)

        row = self._get_row(user_id, cache_type)
        if row is None:
            row = CoachingCache(user_id=user_id, cache_type=cache_type)
            self._db.add(row)

        row.generated_content = content
        row.generated_at = now
        row.expires_at = expires
        row.source_hash = source_hash
        row.model_version = model_version

        self._db.flush()
        return row

    def invalidate_cache(
        self,
        user_id: uuid.UUID,
        cache_types: Optional[list[str]] = None,
    ) -> int:
        """
        Delete cached entries for a user, optionally filtered by type.

        Args:
            user_id:     The user's UUID.
            cache_types: If provided, only these cache types are deleted.
                         If None, ALL cache entries for the user are deleted.

        Returns:
            Number of rows deleted.
        """
        query = self._db.query(CoachingCache).filter(
            CoachingCache.user_id == user_id
        )
        if cache_types is not None:
            query = query.filter(CoachingCache.cache_type.in_(cache_types))

        deleted = query.delete(synchronize_session="fetch")
        return deleted

    def get_cache_metadata(
        self, user_id: uuid.UUID, cache_type: str
    ) -> Optional[dict]:
        """
        Return metadata about a cached entry (timestamps, hash) without the content.

        Useful for displaying "Last updated X days ago" badges in the UI.

        Returns:
            Dict with keys: generated_at, expires_at, source_hash, model_version
            or None if no row exists.
        """
        row = self._get_row(user_id, cache_type)
        if row is None:
            return None
        return {
            "generated_at": row.generated_at,
            "expires_at": row.expires_at,
            "source_hash": row.source_hash,
            "model_version": row.model_version,
        }

    # ── Private ────────────────────────────────────────────────────────────────

    def _get_row(
        self, user_id: uuid.UUID, cache_type: str
    ) -> Optional[CoachingCache]:
        return (
            self._db.query(CoachingCache)
            .filter(
                CoachingCache.user_id == user_id,
                CoachingCache.cache_type == cache_type,
            )
            .first()
        )
