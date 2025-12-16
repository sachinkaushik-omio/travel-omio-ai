from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from app.config import Settings
from app.schemas.tool_requests import SearchRequest


pytestmark = pytest.mark.asyncio


class _FakeResponse:
    def __init__(self, payload: Any):
        self._payload = payload

    def json(self) -> Any:
        return self._payload


class _FakeAsyncClient:
    """
    Avoid creating a real httpx.AsyncClient (which may attempt to touch SSL/cert
    stores in restricted sandboxes even if we fully mock the request layer).
    """

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


async def test_search_tickets_builds_contract_params_and_defaults(monkeypatch: pytest.MonkeyPatch):
    import app.clients.search_api as search_mod

    captured: dict[str, Any] = {}

    async def fake_retrying_request(method: str, url: str, *, client, headers=None, json=None, params=None):
        captured["method"] = method
        captured["url"] = url
        captured["headers"] = headers
        captured["params"] = params
        return _FakeResponse(
            {
                "carriers": [],
                "outboundSchedules": [],
                "combinedSchedules": [],
                "inboundSchedules": [],
                "departureDate": "2025-01-01",
                "fromPosId": "1",
                "toPosId": "2",
                "link": "https://example.com/search",
            }
        )

    monkeypatch.setattr(search_mod, "retrying_request", fake_retrying_request, raising=True)
    monkeypatch.setattr(search_mod.httpx, "AsyncClient", _FakeAsyncClient, raising=True)

    settings = Settings(
        _env_file=None,
        omio_base_url="https://api.omio.com/v2/",
        discovery_api_key="k",
    )  # type: ignore[arg-type]

    req = SearchRequest(origin_id="1", destination_id="2", departure_date=date(2025, 1, 1))
    out = await search_mod.search_tickets(req, settings=settings)
    assert out == []

    assert captured["method"] == "get"
    assert captured["url"] == "/discovery/results"
    assert captured["headers"]["Authorization"] == "Bearer k"

    params = captured["params"]
    assert params["fromId"] == 1
    assert params["toId"] == 2
    assert params["outboundDate"] == "2025-01-01"
    assert params["locale"] == "en"
    assert params["currency"] == "EUR"
    assert params["travelModes"] == "bus,train,flight"
    assert params["adults"] == "1"
    assert params["children"] == "0"
    assert params["infants"] == "0"


async def test_search_tickets_round_trip_defaults_allow_combined(monkeypatch: pytest.MonkeyPatch):
    import app.clients.search_api as search_mod

    captured: dict[str, Any] = {}

    async def fake_retrying_request(method: str, url: str, *, client, headers=None, json=None, params=None):
        captured["params"] = params
        return _FakeResponse(
            {
                "carriers": [],
                "outboundSchedules": [],
                "combinedSchedules": [],
                "inboundSchedules": [],
                "link": "https://example.com/search",
            }
        )

    monkeypatch.setattr(search_mod, "retrying_request", fake_retrying_request, raising=True)
    monkeypatch.setattr(search_mod.httpx, "AsyncClient", _FakeAsyncClient, raising=True)

    settings = Settings(_env_file=None, omio_base_url="https://api.omio.com/v2/")  # type: ignore[arg-type]
    req = SearchRequest(
        origin_id="1",
        destination_id="2",
        departure_date=date(2025, 1, 1),
        return_date=date(2025, 1, 2),
    )
    await search_mod.search_tickets(req, settings=settings)

    params = captured["params"]
    assert params["inboundDate"] == "2025-01-02"
    assert params["allowCombinedSchedules"] == "true"


async def test_search_tickets_maps_ticket_fields_including_booking_link(monkeypatch: pytest.MonkeyPatch):
    import app.clients.search_api as search_mod

    async def fake_retrying_request(method: str, url: str, *, client, headers=None, json=None, params=None):
        return _FakeResponse(
            {
                "carriers": [
                    {
                        "id": "c1",
                        "name": "CarrierOne",
                        "logoURL": "https://cdn.example.com/logo.png",
                    }
                ],
                "link": "https://example.com/fallback-link",
                "outboundSchedules": [
                    {
                        "id": "s-out-1",
                        "departureAt": "2025-12-13T10:00:00.000Z",
                        "arrivalAt": "2025-12-13T12:30:00.000Z",
                        "carrierId": "c1",
                        "currency": "EUR",
                        "priceCents": 1234,
                        "providerId": "p1",
                        "travelMode": "train",
                        "link": "https://example.com/schedule-link",
                        "segmentIDs": ["seg-1"],
                    }
                ],
                "combinedSchedules": [],
                "inboundSchedules": [],
                "departureDate": "2025-12-13",
                "fromPosId": "1",
                "toPosId": "2",
            }
        )

    monkeypatch.setattr(search_mod, "retrying_request", fake_retrying_request, raising=True)
    monkeypatch.setattr(search_mod.httpx, "AsyncClient", _FakeAsyncClient, raising=True)

    settings = Settings(_env_file=None, omio_base_url="https://api.omio.com/v2/")  # type: ignore[arg-type]
    req = SearchRequest(origin_id="1", destination_id="2", departure_date=date(2025, 12, 13))

    out = await search_mod.search_tickets(req, settings=settings)
    assert len(out) == 1
    t = out[0]

    assert t.id == "s-out-1"
    assert t.price == 12.34
    assert t.currency == "EUR"
    assert t.carrier == "CarrierOne"
    assert t.carrier_id == "c1"
    assert t.carrier_logo_url == "https://cdn.example.com/logo.png"
    assert t.travel_mode == "train"
    assert t.provider_id == "p1"
    assert t.schedule_type == "outbound"
    assert t.booking_link == "https://example.com/schedule-link"
    assert t.duration_minutes == 150
    assert t.stops == 0  # segmentIDs: ["seg-1"] -> 0 stops (direct)


async def test_search_tickets_computes_stops_from_segment_ids(monkeypatch: pytest.MonkeyPatch):
    """Test that stops are correctly computed from segmentIDs:
    - 1 segment = 0 stops (direct)
    - 2 segments = 1 stop
    - 3 segments = 2 stops
    - Missing/empty segmentIDs = 0 stops (assume direct)
    """
    import app.clients.search_api as search_mod

    async def fake_retrying_request(method: str, url: str, *, client, headers=None, json=None, params=None):
        return _FakeResponse(
            {
                "carriers": [],
                "link": "https://example.com/fallback",
                "outboundSchedules": [
                    {
                        "id": "direct",
                        "departureAt": "2025-12-13T10:00:00.000Z",
                        "arrivalAt": "2025-12-13T12:00:00.000Z",
                        "priceCents": 1000,
                        "currency": "EUR",
                        "segmentIDs": ["seg-1"],  # 1 segment = 0 stops
                    },
                    {
                        "id": "one-stop",
                        "departureAt": "2025-12-13T11:00:00.000Z",
                        "arrivalAt": "2025-12-13T14:00:00.000Z",
                        "priceCents": 800,
                        "currency": "EUR",
                        "segmentIDs": ["seg-1", "seg-2"],  # 2 segments = 1 stop
                    },
                    {
                        "id": "two-stops",
                        "departureAt": "2025-12-13T12:00:00.000Z",
                        "arrivalAt": "2025-12-13T16:00:00.000Z",
                        "priceCents": 600,
                        "currency": "EUR",
                        "segmentIDs": ["seg-1", "seg-2", "seg-3"],  # 3 segments = 2 stops
                    },
                    {
                        "id": "missing-segments",
                        "departureAt": "2025-12-13T13:00:00.000Z",
                        "arrivalAt": "2025-12-13T15:00:00.000Z",
                        "priceCents": 1200,
                        "currency": "EUR",
                        # segmentIDs missing -> assume direct (0 stops)
                    },
                    {
                        "id": "empty-segments",
                        "departureAt": "2025-12-13T14:00:00.000Z",
                        "arrivalAt": "2025-12-13T16:00:00.000Z",
                        "priceCents": 1100,
                        "currency": "EUR",
                        "segmentIDs": [],  # Empty array -> 0 stops
                    },
                ],
                "combinedSchedules": [],
                "inboundSchedules": [],
            }
        )

    monkeypatch.setattr(search_mod, "retrying_request", fake_retrying_request, raising=True)
    monkeypatch.setattr(search_mod.httpx, "AsyncClient", _FakeAsyncClient, raising=True)

    settings = Settings(_env_file=None, omio_base_url="https://api.omio.com/v2/")  # type: ignore[arg-type]
    req = SearchRequest(origin_id="1", destination_id="2", departure_date=date(2025, 12, 13))

    out = await search_mod.search_tickets(req, settings=settings)
    assert len(out) == 5

    # Direct: 1 segment = 0 stops
    assert out[0].id == "direct"
    assert out[0].stops == 0

    # One stop: 2 segments = 1 stop
    assert out[1].id == "one-stop"
    assert out[1].stops == 1

    # Two stops: 3 segments = 2 stops
    assert out[2].id == "two-stops"
    assert out[2].stops == 2

    # Missing segmentIDs: assume direct (0 stops)
    assert out[3].id == "missing-segments"
    assert out[3].stops == 0

    # Empty segmentIDs: 0 stops
    assert out[4].id == "empty-segments"
    assert out[4].stops == 0

