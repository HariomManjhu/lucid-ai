"""
services/coaching_service.py
----------------------------
Business logic for generating and caching the Daily Coaching Card.

Workflow:
1. Check for a valid cached card for today.
2. If found, return it.
3. If not found or invalidated:
   - Gather user info, summary stats, pattern insights, ML predictions, and recent dreams.
   - Build a structured, data-rich prompt.
   - Call the configured Gemini text model (via GeminiTask.DREAM_ANALYSIS).
   - Save the raw inputs, LLM narrative, and ML recommendations into the DB.
4. Return the card.
"""

import uuid
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from models.coaching_card import CoachingCard
from models.user import User
from services.stats_service import get_summary_stats
from services.entry_service import get_dream_entries
from services.ml_service import get_tonight_prediction, get_all_patterns, is_ml_ready
from services.coaching_cache_service import CoachingCacheService
from ai.prompt_builder import (
    COACH_SYSTEM_INSTRUCTION,
    build_coaching_card_prompt,
    build_sleep_profile_prompt,
    build_habit_recommendations_prompt,
)
from ai.gemini_client import GeminiModelUnavailableError, generate
from config.constants import GeminiTask


def _fallback_coaching_narrative(
    username: str,
    stats: dict,
    ml_result: Optional[dict],
    error: Exception,
) -> str:
    """Build a deterministic card when Gemini model routing is unavailable."""
    best_technique = stats.get("best_technique") or "MILD"
    avg_sleep = stats.get("avg_sleep_hours")
    lucid_rate = stats.get("lucid_rate_pct", 0)

    sleep_line = (
        f"Your recent average sleep is {avg_sleep:.1f} hours."
        if avg_sleep
        else "You do not have enough recent sleep-duration data yet."
    )
    confidence_line = ""
    if ml_result and ml_result.get("success") and ml_result.get("probability") is not None:
        confidence_line = (
            f"\n\nEstimated lucidity chance tonight: {ml_result['probability'] * 100:.0f}%."
        )

    return (
        f"### Tonight's Focus\n"
        f"{username}, Gemini text generation is temporarily unavailable, so this card "
        f"uses your logged stats instead.\n\n"
        f"- Practice {best_technique} before sleep.\n"
        f"- Keep the journal ready beside your bed and record dreams immediately after waking.\n"
        f"- Do 3-5 calm reality checks during the evening.\n"
        f"- {sleep_line}\n\n"
        f"Recent lucid rate: {lucid_rate:.0f}%."
        f"{confidence_line}\n\n"
        f"_AI model issue: {error}_"
    )

def get_semi_static_coaching(db: Session, user_id: uuid.UUID) -> dict:
    """
    Retrieve or generate Tier 2 semi-static coaching content.
    Caches for 7 days, or regenerates if the underlying data hash changes.
    """
    cache_svc = CoachingCacheService(db)
    
    user = db.query(User).filter(User.id == user_id).first()
    username = user.username if user else "Dreamer"
    
    # Gather data for profiling
    stats = get_summary_stats(db, user_id)
    patterns = get_all_patterns(db, user_id)
    
    # 1. Sleep Profile
    profile_data = {"stats": stats, "patterns": patterns}
    if cache_svc.is_cache_valid(user_id, "sleep_profile", profile_data):
        sleep_profile = cache_svc.get_cached(user_id, "sleep_profile")
    else:
        prompt = build_sleep_profile_prompt(username, stats, patterns)
        try:
            sleep_profile = generate(
                prompt=prompt,
                task=GeminiTask.DREAM_ANALYSIS,
                system_instruction=COACH_SYSTEM_INSTRUCTION,
                temperature=0.7,
            )
        except GeminiModelUnavailableError:
            sleep_profile = "Could not generate profile at this time due to model unavailability."
        
        cache_svc.save_cache(user_id, "sleep_profile", sleep_profile, profile_data)
        
    # Metadata for UI
    profile_meta = cache_svc.get_cache_metadata(user_id, "sleep_profile")
        
    return {
        "sleep_profile": sleep_profile,
        "sleep_profile_generated_at": profile_meta["generated_at"] if profile_meta else None,
    }



def get_today_coaching_card(
    db: Session,
    user_id: uuid.UUID,
    force_refresh: bool = False,
) -> CoachingCard:
    """
    Retrieve today's coaching card for a user, generating it if it doesn't
    exist or is marked invalid.

    Args:
        db:            Active SQLAlchemy session.
        user_id:       The user UUID.
        force_refresh: If True, bypass the cache and generate a new card.

    Returns:
        CoachingCard ORM model.
    """
    today = date.today()

    # We will gather the source data first so we can hash it.
    stats = get_summary_stats(db, user_id)
    patterns = get_all_patterns(db, user_id)
    
    # Fetch tonight's prediction if ML ready
    ml_result = None
    if is_ml_ready(db, user_id):
        ml_result = get_tonight_prediction(
            db,
            user_id,
            technique=stats.get("best_technique") or "MILD",
            wbtb_used=False,
            stress_level=2,
        )

    # Fetch 5 recent dreams for context
    raw_dreams = get_dream_entries(db, user_id, limit=5)
    recent_dreams = [
        {
            "date": str(d.entry_date),
            "is_lucid": d.is_lucid,
            "recall_quality": d.recall_quality,
            "journal_text": d.journal_text,
        }
        for d in raw_dreams
    ]
    
    # Compute the source hash for today's data
    source_data = {
        "stats": stats,
        "patterns": patterns,
        "ml_result": ml_result,
        "recent_dreams": recent_dreams,
    }
    
    import json
    import hashlib
    # Simple hash function for dict
    def hash_dict(d: dict) -> str:
        try:
            s = json.dumps(d, sort_keys=True, default=str)
        except Exception:
            s = repr(sorted(d.items()))
        return hashlib.sha256(s.encode()).hexdigest()
        
    current_hash = hash_dict(source_data)

    # 1. Check cache if not forced
    if not force_refresh:
        cached_card = (
            db.query(CoachingCard)
            .filter(
                CoachingCard.user_id == user_id,
                CoachingCard.generated_for_date == today,
                CoachingCard.invalidated_at.is_(None),
            )
            .first()
        )
        if cached_card:
            # Check if the data hash matches
            cached_hash = (cached_card.raw_findings or {}).get("source_hash")
            if cached_hash == current_hash:
                return cached_card
            else:
                # Invalidate because hash mismatched
                cached_card.invalidated_at = datetime.now(timezone.utc)


    # If an invalid/older card exists for today, we can soft delete / invalidate it
    old_today_cards = (
        db.query(CoachingCard)
        .filter(
            CoachingCard.user_id == user_id,
            CoachingCard.generated_for_date == today,
        )
        .all()
    )
    for c in old_today_cards:
        if c.invalidated_at is None:
            c.invalidated_at = datetime.now(timezone.utc)

    user = db.query(User).filter(User.id == user_id).first()
    username = user.username if user else "Dreamer"


    # 3. Generate prompt and call the configured Gemini text model
    prompt = build_coaching_card_prompt(
        username=username,
        stats=stats,
        patterns=patterns,
        ml_result=ml_result,
        recent_dreams=recent_dreams,
        today_date=today,
    )

    llm_error = None
    try:
        narrative = generate(
            prompt=prompt,
            task=GeminiTask.DREAM_ANALYSIS,
            system_instruction=COACH_SYSTEM_INSTRUCTION,
            temperature=0.7,
        )
    except GeminiModelUnavailableError as exc:
        llm_error = str(exc)
        narrative = _fallback_coaching_narrative(
            username=username,
            stats=stats,
            ml_result=ml_result,
            error=exc,
        )

    # 4. Extract indicators from ML/stats
    rec_technique = None
    confidence = None
    recommendations_list = []

    if ml_result and ml_result.get("success"):
        optimal = ml_result.get("optimal", {})
        rec_technique = optimal.get("best_technique", "MILD")
        confidence = ml_result.get("probability")
        recommendations_list.append({
            "type": "technique",
            "action": f"Practice {rec_technique}",
            "reason": f"ML prediction indicates a {confidence*100:.0f}% success probability." if confidence else ""
        })

    # Save to database
    findings = {
        "source_hash": current_hash,
        "stats": stats,
        "patterns": patterns,
        "ml_result": ml_result,
        "llm_error": llm_error,
    }

    import math
    def clean_nan(obj):
        if isinstance(obj, float) and math.isnan(obj):
            return None
        elif isinstance(obj, dict):
            return {k: clean_nan(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [clean_nan(x) for x in obj]
        return obj
    
    findings = clean_nan(findings)

    card = CoachingCard(
        user_id=user_id,
        generated_for_date=today,
        raw_findings=findings,
        recommendations=recommendations_list,
        explanation_text=narrative,
        technique_suggestion=rec_technique,
        confidence_score=confidence,
    )
    db.add(card)
    db.flush()

    return card


def submit_card_feedback(
    db: Session,
    card_id: uuid.UUID,
    was_followed: bool,
    outcome_rating: Optional[int] = None,
) -> CoachingCard:
    """Submit feedback on whether the user followed the card and what the outcome was."""
    card = db.query(CoachingCard).filter(CoachingCard.id == card_id).first()
    if not card:
        raise ValueError("Coaching card not found.")

    card.was_followed = was_followed
    if outcome_rating is not None:
        if not (1 <= outcome_rating <= 10):
            raise ValueError("Outcome rating must be between 1 and 10.")
        card.outcome_rating = outcome_rating

    db.flush()
    return card
