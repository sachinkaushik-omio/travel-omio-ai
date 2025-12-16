"""Unit tests for LLM-based date_resolver with mocked LLM calls."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock, patch

import pytest

from app.graph.date_resolver import resolve_date
from app.schemas.tool_requests import (
    DateInterpretation,
    DateResolverRequest,
    DateResolverResponse,
    ResolutionType,
)


@pytest.fixture
def mock_llm():
    """Fixture to mock ChatOpenAI for all tests."""
    with patch("app.graph.date_resolver._build_llm") as mock_build:
        mock_llm_instance = MagicMock()
        mock_build.return_value = mock_llm_instance
        yield mock_llm_instance


def test_resolve_today(mock_llm):
    """Test 'today' resolves to anchor date."""
    # Mock LLM to return a valid DateResolverResponse
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 14),
        end_date=None,
        resolution_type=ResolutionType.SINGLE_DATE,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="UTC",
        needs_clarification=False,
        matched_pattern="today",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="I want to travel today",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
    )
    response = resolve_date(request)

    assert response.start_date == date(2025, 12, 14)
    assert response.end_date is None
    assert response.resolution_type == ResolutionType.SINGLE_DATE
    assert response.needs_clarification is False


def test_resolve_tomorrow(mock_llm):
    """Test 'tomorrow' resolves to anchor date + 1."""
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 15),
        end_date=None,
        resolution_type=ResolutionType.SINGLE_DATE,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="UTC",
        needs_clarification=False,
        matched_pattern="tomorrow",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="tomorrow",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
    )
    response = resolve_date(request)

    assert response.start_date == date(2025, 12, 15)
    assert response.end_date is None
    assert response.resolution_type == ResolutionType.SINGLE_DATE
    assert response.needs_clarification is False


def test_resolve_in_3_days(mock_llm):
    """Test 'in 3 days' resolves to anchor date + 3."""
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 17),
        end_date=None,
        resolution_type=ResolutionType.SINGLE_DATE,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="UTC",
        needs_clarification=False,
        matched_pattern="in_3_days",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="in 3 days",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
    )
    response = resolve_date(request)

    assert response.start_date == date(2025, 12, 17)
    assert response.end_date is None
    assert response.resolution_type == ResolutionType.SINGLE_DATE
    assert response.needs_clarification is False


def test_resolve_next_week_range(mock_llm):
    """Test 'next week' returns a date range with clarification needed."""
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 15),
        end_date=date(2025, 12, 21),
        resolution_type=ResolutionType.DATE_RANGE,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="UTC",
        needs_clarification=True,
        clarification_question="I found dates from 2025-12-15 to 2025-12-21. Which day would you prefer?",
        matched_pattern="next_week_rolling",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="next week",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
        interpretation=DateInterpretation.ROLLING_7_DAYS,
    )
    response = resolve_date(request)

    assert response.start_date == date(2025, 12, 15)
    assert response.end_date == date(2025, 12, 21)
    assert response.resolution_type == ResolutionType.DATE_RANGE
    assert response.needs_clarification is True
    assert "2025-12-15" in response.clarification_question


def test_resolve_iso_date(mock_llm):
    """Test explicit ISO date is recognized."""
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 25),
        end_date=None,
        resolution_type=ResolutionType.SINGLE_DATE,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="UTC",
        needs_clarification=False,
        matched_pattern="iso_date",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="Book a ticket for 2025-12-25",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
    )
    response = resolve_date(request)

    assert response.start_date == date(2025, 12, 25)
    assert response.end_date is None
    assert response.resolution_type == ResolutionType.SINGLE_DATE
    assert response.needs_clarification is False


def test_resolve_unresolved_phrase(mock_llm):
    """Test unrecognized phrase returns unresolved with clarification."""
    expected_response = DateResolverResponse(
        start_date=None,
        end_date=None,
        resolution_type=ResolutionType.UNRESOLVED,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="UTC",
        needs_clarification=True,
        clarification_question="I couldn't understand the date reference. Could you provide a specific date?",
        matched_pattern="unresolved",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="sometime soon",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
    )
    response = resolve_date(request)

    assert response.start_date is None
    assert response.end_date is None
    assert response.resolution_type == ResolutionType.UNRESOLVED
    assert response.needs_clarification is True
    assert "specific date" in response.clarification_question.lower()


def test_timezone_propagation(mock_llm):
    """Test that timezone is correctly passed to LLM and echoed in response."""
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 15),
        end_date=None,
        resolution_type=ResolutionType.SINGLE_DATE,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="America/Los_Angeles",
        needs_clarification=False,
        matched_pattern="tomorrow",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="tomorrow",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
        timezone="America/Los_Angeles",
    )
    response = resolve_date(request)

    assert response.timezone_used == "America/Los_Angeles"
    # Verify timezone was passed in the prompt
    invoke_call = mock_llm.with_structured_output.return_value.invoke.call_args
    assert invoke_call[0][0]["timezone"] == "America/Los_Angeles"


def test_interpretation_propagation(mock_llm):
    """Test that interpretation is correctly passed to LLM and echoed in response."""
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 15),
        end_date=date(2025, 12, 21),
        resolution_type=ResolutionType.DATE_RANGE,
        interpretation_used=DateInterpretation.CALENDAR_WEEK_MON,
        timezone_used="UTC",
        needs_clarification=True,
        clarification_question="Which day in the week?",
        matched_pattern="next_week",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="next week",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
        interpretation=DateInterpretation.CALENDAR_WEEK_MON,
    )
    response = resolve_date(request)

    assert response.interpretation_used == DateInterpretation.CALENDAR_WEEK_MON
    # Verify interpretation was passed in the prompt
    invoke_call = mock_llm.with_structured_output.return_value.invoke.call_args
    assert invoke_call[0][0]["interpretation"] == "calendar_week_mon"


def test_llm_failure_fallback(mock_llm):
    """Test that LLM failures fall back to unresolved response."""
    # Mock LLM to raise an exception
    mock_llm.with_structured_output.return_value.invoke.side_effect = Exception("LLM API error")
    
    request = DateResolverRequest(
        text="next Friday",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
    )
    response = resolve_date(request)

    # Should return unresolved with fallback message
    assert response.resolution_type == ResolutionType.UNRESOLVED
    assert response.start_date is None
    assert response.end_date is None
    assert response.needs_clarification is True
    assert "couldn't understand" in response.clarification_question.lower()
    assert response.matched_pattern == "llm_error_fallback"


def test_invalid_response_type_fallback(mock_llm):
    """Test that invalid LLM response types fall back to unresolved."""
    # Mock LLM to return a non-DateResolverResponse object
    mock_llm.with_structured_output.return_value.invoke.return_value = {"invalid": "response"}
    
    request = DateResolverRequest(
        text="tomorrow",
        anchor_datetime_utc="2025-12-14T10:00:00Z",
    )
    response = resolve_date(request)

    # Should return unresolved with fallback message
    assert response.resolution_type == ResolutionType.UNRESOLVED
    assert response.start_date is None
    assert response.needs_clarification is True
    assert response.matched_pattern == "llm_error_fallback"


def test_anchor_datetime_defaults_to_now(mock_llm):
    """Test that omitting anchor_datetime_utc defaults to current time."""
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 15),
        end_date=None,
        resolution_type=ResolutionType.SINGLE_DATE,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="UTC",
        needs_clarification=False,
        matched_pattern="tomorrow",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(text="tomorrow")  # No anchor_datetime_utc
    response = resolve_date(request)

    # Should resolve without error (using server time as anchor)
    assert response.resolution_type == ResolutionType.SINGLE_DATE
    assert response.start_date is not None
    
    # Verify that some anchor datetime was passed to the LLM
    invoke_call = mock_llm.with_structured_output.return_value.invoke.call_args
    assert "anchor_datetime_utc" in invoke_call[0][0]
    assert invoke_call[0][0]["anchor_datetime_utc"] != ""


def test_prompt_construction(mock_llm):
    """Test that the prompt is constructed correctly with all required fields."""
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 15),
        end_date=None,
        resolution_type=ResolutionType.SINGLE_DATE,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="Europe/London",
        needs_clarification=False,
        matched_pattern="tomorrow",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="I want to travel tomorrow",
        anchor_datetime_utc="2025-12-14T15:30:00Z",
        timezone="Europe/London",
        interpretation=DateInterpretation.ROLLING_7_DAYS,
    )
    resolve_date(request)
    
    # Verify the prompt was invoked with correct parameters
    invoke_call = mock_llm.with_structured_output.return_value.invoke.call_args
    prompt_vars = invoke_call[0][0]
    
    assert prompt_vars["text"] == "I want to travel tomorrow"
    assert "2025-12-14" in prompt_vars["anchor_datetime_utc"]
    assert prompt_vars["timezone"] == "Europe/London"
    assert prompt_vars["interpretation"] == "rolling_7_days"


def test_flexible_phrasing(mock_llm):
    """Test that LLM can handle variations and typos in date phrases."""
    # Simulate LLM successfully parsing a messy phrase
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 17),
        end_date=None,
        resolution_type=ResolutionType.SINGLE_DATE,
        interpretation_used=DateInterpretation.ROLLING_7_DAYS,
        timezone_used="UTC",
        needs_clarification=False,
        matched_pattern="in_3_days",
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(
        text="umm like maybe in three days or so",  # Messy phrasing
        anchor_datetime_utc="2025-12-14T10:00:00Z",
    )
    response = resolve_date(request)

    # LLM should successfully parse this to "in 3 days"
    assert response.start_date == date(2025, 12, 17)
    assert response.resolution_type == ResolutionType.SINGLE_DATE
