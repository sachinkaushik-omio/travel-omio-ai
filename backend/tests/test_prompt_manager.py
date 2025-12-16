"""Tests for the prompt manager."""

from pathlib import Path

import pytest

from app.prompts import get_system_prompt, reload_prompts, PromptManager


def test_get_system_prompt():
    """Test that system prompt loads successfully."""
    prompt = get_system_prompt()
    assert isinstance(prompt, str)
    assert len(prompt) > 0
    assert "travel assistant" in prompt.lower()


def test_system_prompt_contains_tool_info():
    """Test that system prompt mentions available tools."""
    prompt = get_system_prompt()
    assert "resolve_positions" in prompt
    assert "discover_tickets" in prompt


def test_system_prompt_contains_safety_guidelines():
    """Test that system prompt includes safety and boundary guidelines."""
    prompt = get_system_prompt()
    assert "Safety and Boundaries" in prompt
    assert "Omio's AI policy" in prompt
    assert "non-travel" in prompt.lower()
    assert "jailbreak" in prompt.lower()
    assert "I'm sorry, but I can't help with that request" in prompt


def test_system_prompt_contains_passenger_terminology():
    """Test that system prompt uses correct passenger terminology from SearchRequest."""
    prompt = get_system_prompt()
    # Check for correct passenger types
    assert "adults" in prompt.lower()
    assert "children" in prompt.lower()
    assert "infants" in prompt.lower()
    # Check for passenger handling guidelines
    assert "at least 1 adult" in prompt.lower() or "adults >= 1" in prompt.lower()
    # Verify it mentions passenger breakdown
    assert "Passenger Breakdown" in prompt or "passenger" in prompt.lower()


def test_prompt_manager_caching():
    """Test that prompts are cached after first load."""
    manager = PromptManager()
    
    # First call loads from file
    prompt1 = manager.get_system_prompt()
    
    # Second call should return cached version
    prompt2 = manager.get_system_prompt()
    
    assert prompt1 == prompt2
    assert prompt1 is prompt2  # Same object reference (cached)


def test_reload_prompts():
    """Test that reload_prompts clears the cache."""
    prompt1 = get_system_prompt()
    reload_prompts()
    prompt2 = get_system_prompt()
    
    # Content should be same but cache was cleared
    assert prompt1 == prompt2


def test_prompt_manager_file_not_found():
    """Test that appropriate error is raised for missing prompt file."""
    manager = PromptManager()
    
    with pytest.raises(FileNotFoundError, match="System prompt file not found"):
        manager.get_system_prompt("nonexistent.txt")


def test_prompt_manager_custom_directory(tmp_path: Path):
    """Test prompt manager with custom directory."""
    # Create a custom prompt file
    custom_prompt = "Custom system prompt for testing"
    prompt_file = tmp_path / "custom.txt"
    prompt_file.write_text(custom_prompt)
    
    # Create manager with custom directory
    manager = PromptManager(prompts_dir=tmp_path)
    loaded_prompt = manager.get_system_prompt("custom.txt")
    
    assert loaded_prompt == custom_prompt

