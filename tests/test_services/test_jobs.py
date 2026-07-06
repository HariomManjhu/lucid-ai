"""
tests/test_services/test_jobs.py
---------------------------------
Unit tests for the background nightly analysis job.
Uses standard patch mocks to avoid external API calls.
"""

import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

from jobs.nightly_analysis import run_nightly_job


class TestNightlyAnalysisJob:

    @patch("jobs.nightly_analysis.get_today_coaching_card")
    @patch("jobs.nightly_analysis.get_or_train_model")
    @patch("jobs.nightly_analysis.is_ml_ready")
    @patch("jobs.nightly_analysis.get_db")
    def test_run_nightly_job(
        self,
        mock_get_db,
        mock_ml_ready,
        mock_train_model,
        mock_coaching_card,
    ):
        # 1. Setup mock DB returns
        mock_session = MagicMock()
        mock_db_context = MagicMock()
        mock_db_context.__enter__.return_value = mock_session
        mock_get_db.return_value = mock_db_context

        # Mock User object
        mock_user = MagicMock()
        mock_user.id = "mock-uuid"
        mock_user.username = "mock_dreamer"

        # mock user query return
        mock_session.query.return_value.filter.return_value.all.return_value = [mock_user]

        # ML flags
        mock_ml_ready.return_value = True
        mock_train_model.return_value = (True, {"n_samples": 20}, None)

        # 2. Run job
        summary = run_nightly_job()

        # 3. Assert execution
        assert summary["processed_users"] == 1
        assert summary["ml_retrained"] == 1
        assert summary["cards_pregenerated"] == 1
        assert summary["failures"] == 0

        # Check sub-service calls
        mock_train_model.assert_called_once_with(mock_session, "mock-uuid")
        mock_coaching_card.assert_called_once_with(mock_session, "mock-uuid", force_refresh=True)
