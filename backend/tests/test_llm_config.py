"""
Tests to verify LLM configuration defaults and Chat Completions API usage.
"""
from __future__ import annotations

import pytest
from unittest.mock import Mock, patch

from app.config import Settings, get_settings


def test_default_model_is_gpt_5_2():
    """Verify default model is gpt-5.2."""
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.openai_model == "gpt-5.2"


def test_default_reasoning_effort_is_none():
    """Verify default reasoning_effort is 'none' for speed/cost."""
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.openai_reasoning_effort == "none"


def test_flow_module_constructs_llm_with_correct_parameters():
    """
    Verify that flow.py constructs the LLM with reasoning_effort as a direct parameter.
    This test reads the source code to verify the configuration is correct.
    """
    import inspect
    from app.graph.flow import build_graph
    
    # Get the source code of build_graph
    source = inspect.getsource(build_graph)
    
    # Verify that reasoning_effort is passed as a direct parameter
    assert 'llm_kwargs["reasoning_effort"] = settings.openai_reasoning_effort' in source, \
        "build_graph should pass reasoning_effort as a direct parameter in llm_kwargs"
    
    # Verify use_responses_api is NOT in the source (we're using Chat Completions)
    assert 'use_responses_api' not in source, \
        "build_graph should not use use_responses_api (Chat Completions mode)"
    
    # Verify reasoning={...} nested format is NOT in the source
    assert 'reasoning={"effort"' not in source, \
        "build_graph should not use nested reasoning format (that's for Responses API)"


def test_reasoning_effort_can_be_overridden():
    """Verify reasoning_effort can be overridden via environment/config."""
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        openai_reasoning_effort="medium",
    )
    assert settings.openai_reasoning_effort == "medium"


@pytest.mark.parametrize(
    "effort_value",
    ["none", "low", "medium", "high"],
)
def test_valid_reasoning_effort_values(effort_value: str):
    """Verify all valid reasoning_effort values are accepted."""
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        openai_reasoning_effort=effort_value,
    )
    assert settings.openai_reasoning_effort == effort_value

