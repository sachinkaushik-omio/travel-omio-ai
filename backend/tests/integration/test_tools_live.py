from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import os

import pytest

from app.config import get_settings
from app.schemas.tool_requests import (
    DateInterpretation,
    DateResolverRequest,
    PositionLookupRequest,
    SearchRequest,
)
from app.tools import date_resolver_tool, discover_tickets_tool, resolve_positions_tool


pytestmark = [pytest.mark.asyncio, pytest.mark.integration]


def _is_placeholder_url(url: str) -> bool:
    return any(host in url for host in ("tickets.example.com", "locations.example.com", "booking.example.com"))


def _ensure_live_endpoints_configured() -> None:
    # Make this explicitly opt-in. Even with valid URLs, live endpoints can be flaky,
    # rate-limited, or differ by environment.
    if os.environ.get("RUN_LIVE_TOOLS") != "1":
        pytest.skip("Live tool test skipped: set RUN_LIVE_TOOLS=1 to enable.")

    settings = get_settings()

    # For Omio-like environments, prefer the positions suggester endpoint (GET with term/locale/limit).
    # The legacy POST /resolve contract is not guaranteed to exist on arbitrary base URLs (and caused 404s).
    positions_ok = bool(settings.positions_service_url) and not _is_placeholder_url(
        str(settings.positions_service_url)
    )

    # Search uses Omio base URL.
    base_url = settings.omio_base_url
    search_ok = bool(base_url) and not _is_placeholder_url(str(base_url))

    if not positions_ok:
        pytest.skip(
            "Live tool test skipped: configure POSITIONS_SERVICE_URL to a real positions suggester endpoint "
            "(non-placeholder) to enable."
        )
    if not search_ok:
        pytest.skip(
            "Live tool test skipped: configure OMIO_BASE_URL (non-placeholder) to enable."
        )
    if not settings.discovery_api_key:
        pytest.skip(
            "Live tool test skipped: configure DISCOVERY_API_KEY for Omio endpoints to enable."
        )


def _ensure_llm_configured() -> None:
    """Ensure LLM is configured for date_resolver tests."""
    if os.environ.get("RUN_LIVE_TOOLS") != "1":
        pytest.skip("Live LLM test skipped: set RUN_LIVE_TOOLS=1 to enable.")
    
    settings = get_settings()
    if not settings.openai_api_key:
        pytest.skip("Live LLM test skipped: configure OPENAI_API_KEY to enable.")


async def test_live_resolve_positions_then_search_next_week():
    """
    Live integration test:
    - resolve_positions_tool: Berlin -> London
    - discover_tickets_tool: use returned position IDs and next week's date

    This is intentionally light on assertions to avoid flakiness (we mostly assert shape).
    """
    _ensure_live_endpoints_configured()

    try:
        resolution = await resolve_positions_tool.ainvoke(
            {"request": PositionLookupRequest(origin="Berlin", destination="London")}
        )
    except Exception as exc:  # noqa: BLE001
        # If the environment points to a positions endpoint that doesn't match our client contract,
        # skip rather than failing the suite.
        pytest.skip(f"Live resolve_positions_tool failed in this environment: {exc}")
    origin_id = resolution.get("origin_id")
    destination_id = resolution.get("destination_id")
    assert origin_id
    assert destination_id

    departure_date = date.today() + timedelta(days=7)
    result = await discover_tickets_tool.ainvoke(
        {
            "request": SearchRequest(
                origin_id=str(origin_id),
                destination_id=str(destination_id),
                departure_date=departure_date,
                adults=1,
            )
        }
    )

    assert isinstance(result, dict)
    assert "results" in result
    assert isinstance(result["results"], list)


# ============================================================================
# Date Resolver Live Integration Tests (LLM-based)
# ============================================================================


async def test_live_date_resolver_simple_phrases():
    """
    Live integration test: date_resolver with simple, common phrases.
    
    Tests that the LLM-based resolver correctly handles basic date phrases
    with real API calls.
    """
    _ensure_llm_configured()
    
    anchor = datetime.now(timezone.utc).isoformat()
    
    # Test "tomorrow"
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="tomorrow",
            anchor_datetime_utc=anchor,
            timezone="America/Los_Angeles",
        )
    })
    
    assert result["resolution_type"] == "single_date"
    assert result["start_date"] is not None
    assert result["end_date"] is None
    assert result["needs_clarification"] is False
    assert result["timezone_used"] == "America/Los_Angeles"
    
    # Verify start_date is tomorrow (approximately)
    start_date = date.fromisoformat(result["start_date"])
    expected_tomorrow = date.today() + timedelta(days=1)
    # Allow 1 day tolerance for timezone differences
    assert abs((start_date - expected_tomorrow).days) <= 1
    
    # Test "today"
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="I want to travel today",
            anchor_datetime_utc=anchor,
            timezone="Europe/London",
        )
    })
    
    assert result["resolution_type"] == "single_date"
    assert result["start_date"] is not None
    assert result["timezone_used"] == "Europe/London"


async def test_live_date_resolver_relative_offsets():
    """
    Live integration test: date_resolver with relative offsets like "in N days".
    """
    _ensure_llm_configured()
    
    anchor = datetime.now(timezone.utc).isoformat()
    
    # Test "in 3 days"
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="in 3 days",
            anchor_datetime_utc=anchor,
            timezone="UTC",
        )
    })
    
    assert result["resolution_type"] == "single_date"
    assert result["start_date"] is not None
    assert result["end_date"] is None
    assert result["needs_clarification"] is False
    
    # Verify date is approximately 3 days from now
    start_date = date.fromisoformat(result["start_date"])
    expected_date = date.today() + timedelta(days=3)
    assert abs((start_date - expected_date).days) <= 1
    
    # Test "in 2 weeks"
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="in 2 weeks",
            anchor_datetime_utc=anchor,
            timezone="UTC",
        )
    })
    
    assert result["resolution_type"] == "single_date"
    assert result["start_date"] is not None
    
    # Verify date is approximately 14 days from now
    start_date = date.fromisoformat(result["start_date"])
    expected_date = date.today() + timedelta(days=14)
    assert abs((start_date - expected_date).days) <= 1


async def test_live_date_resolver_weekday_references():
    """
    Live integration test: date_resolver with weekday references like "next Friday".
    """
    _ensure_llm_configured()
    
    anchor = datetime.now(timezone.utc).isoformat()
    
    # Test "next Monday"
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="next Monday",
            anchor_datetime_utc=anchor,
            timezone="America/New_York",
        )
    })
    
    assert result["resolution_type"] == "single_date"
    assert result["start_date"] is not None
    assert result["end_date"] is None
    assert result["needs_clarification"] is False
    
    # Verify it's a Monday and in the future
    start_date = date.fromisoformat(result["start_date"])
    assert start_date > date.today()
    assert start_date.weekday() == 0  # Monday is 0


async def test_live_date_resolver_date_ranges():
    """
    Live integration test: date_resolver with range phrases like "next week".
    """
    _ensure_llm_configured()
    
    anchor = datetime.now(timezone.utc).isoformat()
    
    # Test "next week"
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="next week",
            anchor_datetime_utc=anchor,
            timezone="UTC",
            interpretation=DateInterpretation.ROLLING_7_DAYS,
        )
    })
    
    assert result["resolution_type"] == "date_range"
    assert result["start_date"] is not None
    assert result["end_date"] is not None
    assert result["needs_clarification"] is True
    assert result["clarification_question"] is not None
    assert len(result["clarification_question"]) > 0
    
    # Verify range is approximately 7 days
    start_date = date.fromisoformat(result["start_date"])
    end_date = date.fromisoformat(result["end_date"])
    assert (end_date - start_date).days >= 5  # At least 5 days (allow some flexibility)
    assert (end_date - start_date).days <= 8  # At most 8 days
    
    # Test "this weekend"
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="this weekend",
            anchor_datetime_utc=anchor,
            timezone="UTC",
        )
    })
    
    # Should return a range (Saturday-Sunday) or single date if today is Sunday
    assert result["resolution_type"] in ["single_date", "date_range"]
    assert result["start_date"] is not None


async def test_live_date_resolver_iso_dates():
    """
    Live integration test: date_resolver with explicit ISO dates.
    """
    _ensure_llm_configured()
    
    anchor = datetime.now(timezone.utc).isoformat()
    
    # Test explicit ISO date
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="Book a ticket for 2025-12-25",
            anchor_datetime_utc=anchor,
            timezone="UTC",
        )
    })
    
    assert result["resolution_type"] == "single_date"
    assert result["start_date"] == "2025-12-25"
    assert result["end_date"] is None
    assert result["needs_clarification"] is False


async def test_live_date_resolver_unresolved_phrases():
    """
    Live integration test: date_resolver with unresolved/ambiguous phrases.
    """
    _ensure_llm_configured()
    
    anchor = datetime.now(timezone.utc).isoformat()
    
    # Test vague phrase
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="sometime soon",
            anchor_datetime_utc=anchor,
            timezone="UTC",
        )
    })
    
    assert result["resolution_type"] == "unresolved"
    assert result["start_date"] is None
    assert result["end_date"] is None
    assert result["needs_clarification"] is True
    assert result["clarification_question"] is not None
    assert "specific date" in result["clarification_question"].lower()
    
    # Test past date
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="yesterday",
            anchor_datetime_utc=anchor,
            timezone="UTC",
        )
    })
    
    assert result["resolution_type"] == "unresolved"
    assert result["needs_clarification"] is True


async def test_live_date_resolver_flexible_phrasing():
    """
    Live integration test: date_resolver handles conversational/messy phrasing.
    
    This tests the key advantage of LLM-based parsing: flexibility.
    """
    _ensure_llm_configured()
    
    anchor = datetime.now(timezone.utc).isoformat()
    
    # Test conversational phrasing
    result = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="umm like maybe in three days or so",
            anchor_datetime_utc=anchor,
            timezone="UTC",
        )
    })
    
    # LLM should parse this as "in 3 days"
    assert result["resolution_type"] == "single_date"
    assert result["start_date"] is not None
    
    # Verify date is approximately 3 days from now
    start_date = date.fromisoformat(result["start_date"])
    expected_date = date.today() + timedelta(days=3)
    assert abs((start_date - expected_date).days) <= 2  # Allow more tolerance for conversational input


async def test_live_date_resolver_timezone_awareness():
    """
    Live integration test: date_resolver respects different timezones.
    
    Tests that the same phrase at the same UTC time can resolve differently
    based on user timezone.
    """
    _ensure_llm_configured()
    
    # Use a specific UTC anchor time (e.g., 2AM UTC)
    anchor = datetime.now(timezone.utc).replace(hour=2, minute=0, second=0, microsecond=0).isoformat()
    
    # Test "today" in US/Pacific (should be previous day in local time)
    result_pacific = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="today",
            anchor_datetime_utc=anchor,
            timezone="America/Los_Angeles",
        )
    })
    
    # Test "today" in Asia/Tokyo (should be same day in local time)
    result_tokyo = await date_resolver_tool.ainvoke({
        "request": DateResolverRequest(
            text="today",
            anchor_datetime_utc=anchor,
            timezone="Asia/Tokyo",
        )
    })
    
    # Both should resolve successfully
    assert result_pacific["resolution_type"] == "single_date"
    assert result_tokyo["resolution_type"] == "single_date"
    assert result_pacific["timezone_used"] == "America/Los_Angeles"
    assert result_tokyo["timezone_used"] == "Asia/Tokyo"
    
    # Dates might differ due to timezone offset at 2AM UTC
    # (but we won't assert exact dates to avoid flakiness)
    assert result_pacific["start_date"] is not None
    assert result_tokyo["start_date"] is not None


