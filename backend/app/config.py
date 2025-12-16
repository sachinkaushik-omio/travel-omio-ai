from functools import lru_cache
from typing import Optional

import os
from pydantic import AliasChoices, Field, HttpUrl, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Note: we intentionally ignore unknown env vars so stale keys in `.env` (or container
    # environments) don't crash app startup. This is especially helpful when configs evolve.
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Common names: APP_ENV, ENVIRONMENT, or environment (fallback).
    # Values typically: dev / qa / prod.
    environment: str = Field(
        default="dev",
        validation_alias=AliasChoices("APP_ENV", "ENVIRONMENT", "environment"),
    )
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    
    # Store as string to avoid pydantic-settings JSON parsing issues
    allowed_origins: str = Field(default="http://localhost:3030")

    openai_api_key: str = Field(default="")
    # Default to GPT-5.2; can be overridden via OPENAI_MODEL env var.
    openai_model: str = Field(default="gpt-5.2")
    # For reasoning-capable models, control whether internal reasoning is used.
    # We default to "none" for speed/cost; can be overridden via OPENAI_REASONING_EFFORT.
    # This setting will fail-fast if the model/provider doesn't support reasoning_effort.
    openai_reasoning_effort: str = Field(
        default="none",
        validation_alias=AliasChoices("OPENAI_REASONING_EFFORT", "openai_reasoning_effort"),
    )

    # Couchbase settings
    couchbase_connection_string: str = Field(
        default="couchbase://localhost",
        validation_alias=AliasChoices("COUCHBASE_CONNECTION_STRING", "couchbase_connection_string"),
    )
    couchbase_username: str = Field(
        default="admin",
        validation_alias=AliasChoices("COUCHBASE_USERNAME", "couchbase_username"),
    )
    couchbase_password: str = Field(
        default="password",
        validation_alias=AliasChoices("COUCHBASE_PASSWORD", "couchbase_password"),
    )
    couchbase_bucket: str = Field(
        default="travel_chat",
        validation_alias=AliasChoices("COUCHBASE_BUCKET", "couchbase_bucket"),
    )

    langfuse_host: HttpUrl = Field(default="https://cloud.langfuse.com")
    langfuse_public_key: str = Field(default="")
    langfuse_secret_key: str = Field(default="")

    # Omio base URL, e.g. https://api.omio.com/v2/
    omio_base_url: Optional[HttpUrl] = Field(
        default=None,
        validation_alias=AliasChoices("OMIO_BASE_URL", "omio_base_url"),
    )
    discovery_api_key: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("DISCOVERY_API_KEY", "discovery_api_key"),
    )

    # Ticket/position base URL placeholders were removed in favor of Omio Discovery + positions suggester.
    positions_service_url: Optional[HttpUrl] = Field(
        default=None,
        validation_alias=AliasChoices(
            "POSITIONS_SERVICE_URL",
            "POSITION_SERVICE_URL",
            "positions_service_url",
        ),
    )

    @computed_field
    @property
    def allowed_origins_list(self) -> list[str]:
        """
        Parse allowed_origins string into a list.
        Supports: JSON array, comma-separated, or single URL.
        """
        import json
        
        value = self.allowed_origins
        if not value:
            return ["http://localhost:3030"]
        
        # Try JSON array first
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return parsed
        except Exception:
            pass
        
        # Handle bracketed without quotes, e.g. [http://localhost:3030]
        trimmed = value.strip()
        if trimmed.startswith("[") and trimmed.endswith("]"):
            inner = trimmed[1:-1]
            return [v.strip() for v in inner.split(",") if v.strip()]
        
        # Comma-separated or single value
        return [v.strip() for v in value.split(",") if v.strip()]


@lru_cache
def get_settings() -> Settings:
    # In unit tests we don't want to read `.env` (it may be absent or blocked in some sandboxes).
    # But for live integration runs (RUN_LIVE_TOOLS=1) we DO want `.env` so users can
    # configure real endpoints/keys.
    if (os.environ.get("ENVIRONMENT") == "test" or os.environ.get("PYTEST_CURRENT_TEST")) and os.environ.get(
        "RUN_LIVE_TOOLS"
    ) != "1":
        return Settings(_env_file=None)  # type: ignore[call-arg]
    return Settings()  # type: ignore[call-arg]

