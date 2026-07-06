"""
tests/test_ai/test_ai_pipeline.py
----------------------------------
Unit tests for the AI prompt builder and coaching card service.
Uses standard Python unittest.mock to mock the live Gemini API call.
"""

import pytest
from unittest.mock import patch
from datetime import date

from ai.prompt_builder import (
    build_coaching_card_prompt,
    build_dream_analysis_prompt,
    build_weekly_report_prompt,
)
from services.coaching_service import get_today_coaching_card, submit_card_feedback
from services.entry_service import create_sleep_entry, create_dream_entry
from schemas.sleep_schema import SleepEntryCreate
from schemas.dream_schema import DreamEntryCreate


TODAY = date.today()


# ── Prompt Builder Tests ──────────────────────────────────────────────────────

class TestPromptBuilder:

    def test_build_coaching_card_prompt(self):
        stats = {
            "avg_sleep_hours": 7.8,
            "avg_sleep_quality": 4.1,
            "lucid_rate_pct": 25.0,
            "total_lucid": 3,
            "streak_days": 5,
            "days_logged": 15,
            "best_technique": "MILD",
            "avg_recall_quality": 3.5,
        }
        patterns = {
            "plateau": {"insight": "No plateau detected."},
            "sleep_sweet_spot": {"insight": "Sweet spot around 8.0 hours."},
        }
        ml_result = {
            "success": True,
            "probability": 0.45,
            "optimal": {
                "best_technique": "WBTB",
                "wbtb_recommended": True,
                "best_probability": 0.65,
            }
        }
        recent_dreams = [
            {"date": "2024-06-01", "is_lucid": True, "recall_quality": 4, "journal_text": "Flew in a cloud"}
        ]

        prompt = build_coaching_card_prompt(
            username="test_user",
            stats=stats,
            patterns=patterns,
            ml_result=ml_result,
            recent_dreams=recent_dreams,
            today_date=TODAY,
        )

        assert "test_user" in prompt
        assert "7.8" in prompt
        assert "25" in prompt
        assert "Flew in a cloud" in prompt

    def test_build_dream_analysis_prompt(self):
        prompt = build_dream_analysis_prompt(
            dream_text="I was swimming in a lake",
            dream_signs_noted=["water"],
            is_lucid=False,
            recall_quality=3,
            emotional_tone="positive",
            recurring_signs=["water", "flying"],
            username="dreamer",
        )
        assert "dreamer" in prompt
        assert "swimming in a lake" in prompt
        assert "water" in prompt

    def test_build_weekly_report_prompt(self):
        week_stats = {
            "lucid_count": 2,
            "dreams_count": 5,
            "avg_sleep_hours": 7.2,
            "avg_recall_quality": 3.8,
            "techniques_used": ["MILD", "WBTB"],
            "best_night": "2024-06-03",
        }
        patterns = {
            "sleep_sweet_spot": {"insight": "Sleep sweet spot found."},
        }
        ml_meta = {
            "n_samples": 20,
            "cv_auc_mean": 0.78,
            "top_features": [{"feature": "sleep_hours"}],
        }

        prompt = build_weekly_report_prompt(
            username="explorer",
            week_stats=week_stats,
            patterns=patterns,
            ml_meta=ml_meta,
        )
        assert "explorer" in prompt
        assert "0.78" in prompt
        assert "techniques_used" not in prompt  # check standard output structure


# ── Coaching Card Service Tests ───────────────────────────────────────────────

class TestCoachingService:

    @patch("services.coaching_service.generate")
    def test_get_today_coaching_card_creates_and_caches(self, mock_generate, db, demo_user):
        """Service should call LLM, save to DB, and return cached card on subsequent calls."""
        # 1. Setup mock narrative response
        mock_generate.return_value = "### Tonight's Focus\nDo MILD tonight..."

        # Seed minimal data
        create_sleep_entry(db, demo_user.id, SleepEntryCreate(
            entry_date=TODAY,
            sleep_duration_hours=7.5,
            sleep_quality=3,
        ))
        db.flush()

        # 2. Get card (triggers generation)
        card1 = get_today_coaching_card(db, demo_user.id)
        assert card1.explanation_text == "### Tonight's Focus\nDo MILD tonight..."
        assert card1.generated_for_date == TODAY
        assert mock_generate.call_count == 1

        # 3. Get card again (should hit cache)
        card2 = get_today_coaching_card(db, demo_user.id)
        assert card2.id == card1.id
        assert mock_generate.call_count == 1  # call count should remain 1

    def test_submit_card_feedback(self, db, demo_user):
        # Create a card record
        from models.coaching_card import CoachingCard
        card = CoachingCard(
            user_id=demo_user.id,
            generated_for_date=TODAY,
            raw_findings={},
            explanation_text="guidance",
        )
        db.add(card)
        db.flush()

        updated = submit_card_feedback(db, card.id, was_followed=True, outcome_rating=4)
        assert updated.was_followed is True
        assert updated.outcome_rating == 4

    def test_submit_invalid_feedback_rating_raises(self, db, demo_user):
        from models.coaching_card import CoachingCard
        card = CoachingCard(
            user_id=demo_user.id,
            generated_for_date=TODAY,
            raw_findings={},
            explanation_text="guidance",
        )
        db.add(card)
        db.flush()

        with pytest.raises(ValueError, match="between 1 and 5"):
            submit_card_feedback(db, card.id, was_followed=True, outcome_rating=10)
