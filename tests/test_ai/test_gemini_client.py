"""
tests/test_ai/test_gemini_client.py
-----------------------------------
Tests for Gemini model routing and text-generation fallbacks.
"""

from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from google.api_core.exceptions import NotFound

from ai import gemini_client
from ai.gemini_client import GeminiModelUnavailableError, generate
from config.constants import GeminiTask


def test_pro_model_is_not_rewritten_to_retired_15_pro(monkeypatch):
    monkeypatch.setattr(gemini_client.settings, "gemini_pro_model", "gemini-2.5-flash")

    assert gemini_client._get_model_name(GeminiTask.DREAM_ANALYSIS) == "gemini-2.5-flash"
    assert "gemini-1.5-pro" not in gemini_client._text_model_candidates(
        GeminiTask.DREAM_ANALYSIS
    )


@patch("ai.gemini_client.genai.GenerativeModel")
def test_generate_falls_back_to_configured_flash_when_pro_is_not_found(
    mock_model,
    monkeypatch,
):
    monkeypatch.setattr(gemini_client.settings, "gemini_pro_model", "gemini-2.5-flash")
    monkeypatch.setattr(gemini_client.settings, "gemini_flash_model", "gemini-2.5-flash")

    missing_pro = Mock()
    missing_pro.generate_content.side_effect = NotFound("missing pro")
    working_flash = Mock()
    working_flash.generate_content.return_value = SimpleNamespace(text="flash response")
    mock_model.side_effect = [missing_pro, working_flash]

    result = generate("prompt", task=GeminiTask.DREAM_ANALYSIS)

    assert result == "flash response"
    tried_models = [call.kwargs["model_name"] for call in mock_model.call_args_list]
    assert tried_models == ["gemini-2.5-flash", "gemini-2.5-flash"]


@patch("ai.gemini_client.genai.GenerativeModel")
def test_generate_raises_descriptive_error_when_all_models_are_not_found(
    mock_model,
    monkeypatch,
):
    monkeypatch.setattr(gemini_client.settings, "gemini_pro_model", "missing-pro")
    monkeypatch.setattr(gemini_client.settings, "gemini_flash_model", "missing-flash")

    missing_pro = Mock()
    missing_pro.generate_content.side_effect = NotFound("missing pro")
    missing_flash = Mock()
    missing_flash.generate_content.side_effect = NotFound("missing flash")
    mock_model.side_effect = [missing_pro, missing_flash]

    with pytest.raises(GeminiModelUnavailableError, match="Tried: missing-pro, missing-flash"):
        generate("prompt", task=GeminiTask.DREAM_ANALYSIS)
