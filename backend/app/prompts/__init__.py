"""Prompt management for the travel assistant AI agent."""

from pathlib import Path
from typing import Optional

_PROMPTS_DIR = Path(__file__).parent
_DEFAULT_SYSTEM_PROMPT_FILE = "main_system_prompt.md"


class PromptManager:
    """Manages loading and caching of prompts for the AI agent."""

    def __init__(self, prompts_dir: Optional[Path] = None):
        self.prompts_dir = prompts_dir or _PROMPTS_DIR
        self._cache: dict[str, str] = {}

    def get_system_prompt(self, filename: str = _DEFAULT_SYSTEM_PROMPT_FILE) -> str:
        """
        Load the system prompt from file.
        
        Args:
            filename: Name of the prompt file to load (default: main_system_prompt.md)
            
        Returns:
            The system prompt content as a string
            
        Raises:
            FileNotFoundError: If the prompt file doesn't exist
        """
        cache_key = f"system:{filename}"
        
        if cache_key not in self._cache:
            prompt_path = self.prompts_dir / filename
            if not prompt_path.exists():
                raise FileNotFoundError(
                    f"System prompt file not found: {prompt_path}"
                )
            
            self._cache[cache_key] = prompt_path.read_text(encoding="utf-8").strip()
        
        return self._cache[cache_key]

    def reload_cache(self) -> None:
        """Clear the prompt cache to force reload on next access."""
        self._cache.clear()


# Global prompt manager instance
_prompt_manager = PromptManager()


def get_system_prompt(filename: str = _DEFAULT_SYSTEM_PROMPT_FILE) -> str:
    """
    Get the system prompt for the AI agent.
    
    Args:
        filename: Name of the prompt file to load (default: main_system_prompt.md)
        
    Returns:
        The system prompt content as a string
    """
    return _prompt_manager.get_system_prompt(filename)


def reload_prompts() -> None:
    """Reload all prompts from disk (useful for development/testing)."""
    _prompt_manager.reload_cache()

