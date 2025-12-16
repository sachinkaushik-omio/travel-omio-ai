from __future__ import annotations

from datetime import datetime
from typing import Any, List, Literal, Optional, Tuple

import httpx
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.schemas.tool_requests import SearchRequest
from app.clients.base import APIClientError, retrying_request


class TicketOption(BaseModel):
    id: str
    price: float
    currency: str
    carrier: Optional[str] = None
    carrier_id: Optional[str] = None
    carrier_logo_url: Optional[str] = None
    departure_time: str
    arrival_time: str
    duration_minutes: Optional[int] = None
    travel_mode: Optional[str] = None
    provider_id: Optional[str] = None
    schedule_type: Optional[Literal["outbound", "inbound", "combined"]] = None
    booking_link: Optional[str] = None
    stops: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


def _parse_iso_datetime(value: str) -> Optional[datetime]:
    if not value:
        return None
    # discovery examples use Z; Python's fromisoformat doesn't accept it
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        return None


def _duration_minutes(departure_at: str, arrival_at: str) -> Optional[int]:
    dep = _parse_iso_datetime(departure_at)
    arr = _parse_iso_datetime(arrival_at)
    if not dep or not arr:
        return None
    delta = (arr - dep).total_seconds()
    if delta <= 0:
        return None
    return int(delta // 60)


def _coerce_intlike(value: str) -> str | int:
    """
    Discovery docs describe fromId/toId as integer(int64), but upstream environments
    sometimes accept numeric strings. Coerce digit-only values to int for safety.
    """
    v = str(value)
    return int(v) if v.isdigit() else v


async def search_tickets(payload: SearchRequest, settings: Optional[Settings] = None) -> List[TicketOption]:
    settings = settings or get_settings()
    base_url = settings.omio_base_url
    if not base_url:
        raise APIClientError("omio_base_url is not configured")

    headers: dict[str, str] = {"Accept": "application/json"}
    if settings.discovery_api_key:
        headers["Authorization"] = f"Bearer {settings.discovery_api_key}"

    params: dict[str, Any] = {
        "fromId": _coerce_intlike(payload.origin_id),
        "toId": _coerce_intlike(payload.destination_id),
        "outboundDate": payload.departure_date.isoformat(),
        "travelModes": payload.travel_modes,
        "locale": payload.locale,
        "currency": payload.currency,
        "adults": str(payload.adults),
        "children": str(payload.children),
        "infants": str(payload.infants),
    }

    # Lat/Lon alternative inputs (optional)
    if payload.from_lat is not None:
        params["fromLat"] = payload.from_lat
    if payload.from_lon is not None:
        params["fromLon"] = payload.from_lon
    if payload.to_lat is not None:
        params["toLat"] = payload.to_lat
    if payload.to_lon is not None:
        params["toLon"] = payload.to_lon

    # Round-trip optional inputs
    if payload.return_date:
        params["inboundDate"] = payload.return_date.isoformat()
        # Only meaningful for round trips. Send only when explicitly set (or auto-defaulted).
        if payload.allow_combined_schedules is not None:
            params["allowCombinedSchedules"] = "true" if payload.allow_combined_schedules else "false"

    # Time optional inputs
    if payload.outbound_time:
        params["outboundTime"] = payload.outbound_time
    if payload.inbound_time:
        params["inboundTime"] = payload.inbound_time

    # Other optional query params
    if payload.outbound_id:
        params["outboundId"] = payload.outbound_id
    if payload.ab_test_parameters:
        params["abTestParameters"] = payload.ab_test_parameters

    async with httpx.AsyncClient(
        base_url=str(base_url),
        timeout=httpx.Timeout(30.0, connect=5.0),
    ) as client:
        response = await retrying_request(
            "get",
            "/discovery/results",
            client=client,
            headers=headers,
            params=params,
        )

    data = response.json() or {}
    if not isinstance(data, dict):
        raise APIClientError("Discovery API returned non-object JSON", payload=data)

    carriers = data.get("carriers") or []
    carrier_by_id: dict[str, Any] = {}
    if isinstance(carriers, list):
        for c in carriers:
            if isinstance(c, dict) and c.get("id") is not None:
                carrier_by_id[str(c.get("id"))] = c

    # Prefer schedule-level link; fallback to response-level link.
    response_link = data.get("link")

    # Keep only high-signal top-level metadata to avoid bloating tool outputs.
    discovery_meta = {
        "departureDate": data.get("departureDate"),
        "returnDate": data.get("returnDate"),
        "fromPosId": data.get("fromPosId"),
        "toPosId": data.get("toPosId"),
        "link": response_link,
    }

    typed_schedules: list[Tuple[Literal["outbound", "combined", "inbound"], dict[str, Any]]] = []
    outbound = data.get("outboundSchedules")
    if isinstance(outbound, list):
        typed_schedules.extend([("outbound", s) for s in outbound if isinstance(s, dict)])
    combined = data.get("combinedSchedules")
    if isinstance(combined, list):
        typed_schedules.extend([("combined", s) for s in combined if isinstance(s, dict)])
    inbound = data.get("inboundSchedules")
    if isinstance(inbound, list):
        typed_schedules.extend([("inbound", s) for s in inbound if isinstance(s, dict)])

    mapped: List[TicketOption] = []
    for schedule_type, s in typed_schedules:
        schedule_id = s.get("id")
        departure_at = s.get("departureAt") or ""
        arrival_at = s.get("arrivalAt") or ""
        carrier_id = s.get("carrierId")

        carrier_name = None
        carrier_logo_url = None
        if carrier_id is not None:
            carrier_obj = carrier_by_id.get(str(carrier_id)) or {}
            if isinstance(carrier_obj, dict):
                carrier_name = carrier_obj.get("name")
                carrier_logo_url = carrier_obj.get("logoURL") or carrier_obj.get("logoUrl")

        price_cents = s.get("priceCents")
        try:
            price = float(price_cents) / 100.0 if price_cents is not None else 0.0
        except Exception:
            price = 0.0

        currency = s.get("currency") or data.get("currency") or payload.currency or "EUR"

        booking_link = s.get("link") or response_link

        # Compute stops from segmentIDs: stops = max(len(segmentIDs) - 1, 0)
        # If segmentIDs is missing/invalid, assume direct (stops=0)
        segment_ids = s.get("segmentIDs")
        stops = 0
        if isinstance(segment_ids, list) and len(segment_ids) > 0:
            stops = max(len(segment_ids) - 1, 0)

        mapped.append(
            TicketOption(
                id=str(schedule_id or ""),
                price=price,
                currency=str(currency),
                carrier=str(carrier_name) if carrier_name else None,
                carrier_id=str(carrier_id) if carrier_id is not None else None,
                carrier_logo_url=str(carrier_logo_url) if carrier_logo_url else None,
                departure_time=str(departure_at),
                arrival_time=str(arrival_at),
                duration_minutes=_duration_minutes(str(departure_at), str(arrival_at)),
                travel_mode=str(s.get("travelMode")) if s.get("travelMode") is not None else None,
                provider_id=str(s.get("providerId")) if s.get("providerId") is not None else None,
                schedule_type=schedule_type,
                booking_link=str(booking_link) if booking_link else None,
                stops=stops,
                # Keep metadata lean: discovery-level context only.
                metadata={"discovery": discovery_meta},
            )
        )
    return mapped