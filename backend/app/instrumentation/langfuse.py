from __future__ import annotations

from typing import Optional

from langfuse import Langfuse

from app.config import Settings, get_settings


def get_langfuse_client(settings: Optional[Settings] = None) -> Langfuse:
    settings = settings or get_settings()
    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )


def configure_trace(conversation_id: str, settings: Optional[Settings] = None) -> None:
    """
    Initialize a Langfuse trace for the current request if keys are provided.
    """
    settings = settings or get_settings()
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        return
    client = get_langfuse_client(settings)
    client.trace(id=conversation_id)

