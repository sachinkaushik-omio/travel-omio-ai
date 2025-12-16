from __future__ import annotations

from datetime import date

import pytest

from app.clients.positions_api import PositionResolution
from app.clients.search_api import TicketOption
from app.schemas.tool_requests import DateResolverRequest, PositionLookupRequest, ResolutionType, SearchRequest
from app.tools import ToolExecutionError, date_resolver_tool, discover_tickets_tool, resolve_positions_tool


pytestmark = pytest.mark.asyncio


async def test_search_tickets_tool_success(monkeypatch: pytest.MonkeyPatch):
    import app.tools.tickets as tools_mod

    async def fake_search_tickets(request: SearchRequest, settings=None):
        return [
            TicketOption(
                id="t1",
                price=12.5,
                currency="EUR",
                carrier="ICE",
                departure_time="2025-01-01T10:00:00Z",
                arrival_time="2025-01-01T12:00:00Z",
                duration_minutes=120,
                travel_mode="train",
                metadata={"raw": True},
            )
        ]

    monkeypatch.setattr(tools_mod, "search_tickets", fake_search_tickets, raising=True)

    out = await discover_tickets_tool.ainvoke(
        {
            "request": SearchRequest(
                origin_id="o1",
                destination_id="d1",
                origin="Berlin",
                destination="Paris",
                departure_date=date(2025, 1, 1),
                adults=1,
            )
        }
    )
    assert "results" in out
    assert "summary" in out
    assert out["results"][0]["id"] == "t1"
    assert "Berlin" in out["summary"]
    assert "Paris" in out["summary"]
    assert "1 adult" in out["summary"]
    assert "train" in out["summary"]


async def test_search_tickets_tool_wraps_errors(monkeypatch: pytest.MonkeyPatch):
    import app.tools.tickets as tools_mod

    async def boom(request: SearchRequest, settings=None):
        raise RuntimeError("nope")

    monkeypatch.setattr(tools_mod, "search_tickets", boom, raising=True)

    with pytest.raises(ToolExecutionError, match=r"search_tickets failed:"):
        await discover_tickets_tool.ainvoke(
            {
                "request": SearchRequest(
                    origin_id="o1",
                    destination_id="d1",
                    departure_date=date(2025, 1, 1),
                    adults=1,
                )
            }
        )


async def test_resolve_positions_tool_success(monkeypatch: pytest.MonkeyPatch):
    import app.tools.positions as tools_mod

    async def fake_resolve_positions(request: PositionLookupRequest, settings=None):
        return PositionResolution(origin_id="orig-123", destination_id="dest-456", raw={"ok": True})

    monkeypatch.setattr(tools_mod, "resolve_positions", fake_resolve_positions, raising=True)

    out = await resolve_positions_tool.ainvoke(
        {"request": PositionLookupRequest(origin="Berlin", destination="Paris")}
    )
    assert out["origin_id"] == "orig-123"
    assert out["destination_id"] == "dest-456"


async def test_resolve_positions_tool_wraps_errors(monkeypatch: pytest.MonkeyPatch):
    import app.tools.positions as tools_mod

    async def boom(request: PositionLookupRequest, settings=None):
        raise ValueError("bad")

    monkeypatch.setattr(tools_mod, "resolve_positions", boom, raising=True)

    with pytest.raises(ToolExecutionError, match=r"resolve_positions failed:"):
        await resolve_positions_tool.ainvoke({"request": PositionLookupRequest(origin="Berlin")})


def test_date_resolver_tool_success():
    """Test date_resolver_tool with a simple 'tomorrow' phrase."""
    out = date_resolver_tool.invoke(
        {
            "request": DateResolverRequest(
                text="tomorrow",
                anchor_datetime_utc="2025-12-14T10:00:00Z",
            )
        }
    )
    assert "start_date" in out
    assert out["start_date"] == "2025-12-15"
    assert out["resolution_type"] == ResolutionType.SINGLE_DATE.value
    assert out["needs_clarification"] is False


def test_date_resolver_tool_next_week():
    """Test date_resolver_tool with 'next week' returns a range."""
    out = date_resolver_tool.invoke(
        {
            "request": DateResolverRequest(
                text="next week",
                anchor_datetime_utc="2025-12-14T10:00:00Z",
            )
        }
    )
    assert "start_date" in out
    assert "end_date" in out
    assert out["start_date"] == "2025-12-15"
    assert out["end_date"] == "2025-12-21"
    assert out["resolution_type"] == ResolutionType.DATE_RANGE.value
    assert out["needs_clarification"] is True
    assert "clarification_question" in out


