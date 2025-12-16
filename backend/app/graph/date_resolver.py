"""
LLM-based date resolution logic for converting relative date phrases
into concrete ISO dates using structured output.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.schemas.tool_requests import (
    DateInterpretation,
    DateResolverRequest,
    DateResolverResponse,
    ResolutionType,
)

logger = logging.getLogger(__name__)

# Load the date resolver system prompt from file
_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
_DATE_RESOLVER_PROMPT_FILE = _PROMPTS_DIR / "date_resolver_prompt.md"

def _load_date_resolver_prompt() -> str:
    """Load the date resolver system prompt from file."""
    if not _DATE_RESOLVER_PROMPT_FILE.exists():
        logger.warning(
            "Date resolver prompt file not found: %s. Using fallback prompt.",
            _DATE_RESOLVER_PROMPT_FILE,
        )
        return "You are a date resolution specialist. Parse the date reference and return a structured response."
    return _DATE_RESOLVER_PROMPT_FILE.read_text(encoding="utf-8").strip()

DATE_RESOLVER_SYSTEM_PROMPT = _load_date_resolver_prompt()

USER_PROMPT_TEMPLATE = """Resolve this date reference:

Text: "{text}"
Anchor datetime (UTC): {anchor_datetime_utc}
User timezone: {timezone}
Interpretation preference: {interpretation}

Parse the text and resolve the date reference according to the guidelines."""


def _build_llm() -> ChatOpenAI:
    """Build ChatOpenAI instance with settings from config."""
    settings = get_settings()
    llm_kwargs = {
        "model": settings.openai_model,
        "api_key": settings.openai_api_key,
        "temperature": 0,  # Deterministic output for date parsing
    }
    if settings.openai_reasoning_effort:
        llm_kwargs["reasoning_effort"] = settings.openai_reasoning_effort
    return ChatOpenAI(**llm_kwargs)


def resolve_date(request: DateResolverRequest) -> DateResolverResponse:
    """
    Resolve a relative date phrase into concrete date(s) using an LLM.
    
    Uses structured output to ensure the LLM returns a valid DateResolverResponse.
    Falls back to UNRESOLVED if LLM fails or returns invalid data.
    
    Args:
        request: DateResolverRequest with text, timezone, anchor_datetime_utc, interpretation
    
    Returns:
        DateResolverResponse with resolved dates or unresolved status
    """
    # Determine anchor datetime
    if request.anchor_datetime_utc:
        try:
            anchor_dt = datetime.fromisoformat(request.anchor_datetime_utc.replace("Z", "+00:00"))
            anchor_str = anchor_dt.isoformat()
        except (ValueError, AttributeError):
            # Fallback to now if parsing fails
            anchor_dt = datetime.now(timezone.utc)
            anchor_str = anchor_dt.isoformat()
    else:
        anchor_dt = datetime.now(timezone.utc)
        anchor_str = anchor_dt.isoformat()
    
    # Build prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", DATE_RESOLVER_SYSTEM_PROMPT),
        ("user", USER_PROMPT_TEMPLATE),
    ])
    
    try:
        # Build LLM with structured output
        llm = _build_llm()
        structured_llm = llm.with_structured_output(DateResolverResponse)
        
        # Create chain
        chain = prompt | structured_llm
        
        # Invoke with request data
        response = chain.invoke({
            "text": request.text,
            "anchor_datetime_utc": anchor_str,
            "timezone": request.timezone or "UTC",
            "interpretation": request.interpretation.value,
        })
        
        # Validate response
        if not isinstance(response, DateResolverResponse):
            logger.warning("LLM returned non-DateResolverResponse: %s", type(response))
            raise ValueError("Invalid response type from LLM")
        
        # Ensure interpretation_used and timezone_used are set correctly
        response.interpretation_used = request.interpretation
        response.timezone_used = request.timezone or "UTC"
        
        logger.info(
            "Date resolved: text=%s, type=%s, start=%s, end=%s",
            request.text,
            response.resolution_type,
            response.start_date,
            response.end_date,
        )
        
        return response
        
    except Exception as exc:  # noqa: BLE001
        # Log error and return unresolved response
        logger.exception("Date resolution failed for text=%s: %s", request.text, exc)
        
        return DateResolverResponse(
            start_date=None,
            end_date=None,
            resolution_type=ResolutionType.UNRESOLVED,
            interpretation_used=request.interpretation,
            timezone_used=request.timezone or "UTC",
            needs_clarification=True,
            clarification_question=(
                "I couldn't understand the date reference. Could you provide a specific date "
                "(e.g., 'tomorrow', '2025-12-25', 'next Monday')?"
            ),
            matched_pattern="llm_error_fallback",
        )
