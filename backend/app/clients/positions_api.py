from __future__ import annotations

from typing import Any, Optional

import httpx
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.schemas.tool_requests import PositionLookupRequest
from app.clients.base import APIClientError, retrying_request


class PositionResolution(BaseModel):
    origin_id: Optional[str] = None
    destination_id: Optional[str] = None
    raw: dict[str, Any] = Field(default_factory=dict)


async def _get_location_base(
    *,
    term: str,
    settings: Settings,
    locale: str,
    limit: int = 1,
) -> Optional[dict[str, Any]]:
    """
    Calls the "positions suggester" endpoint:
      GET {POSITIONS_SERVICE_URL}/?locale=en&term=...&limit=20
    Returns the first entry from the list, or None.
    """
    if not settings.positions_service_url:
        raise APIClientError("positions_service_url is not configured")

    # NOTE: For Omio, configure POSITIONS_SERVICE_URL with a trailing slash
    # (e.g. `http://api.omio.com/nemo/positions/suggest/`), otherwise some
    # environments return 424.
    url = str(settings.positions_service_url)
    params = {"locale": locale, "term": term, "limit": limit}
    headers = {"Accept": "application/json"}

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(10.0, connect=5.0),
        follow_redirects=True,
    ) as client:
        response = await retrying_request(
            "get",
            url,
            client=client,
            headers=headers,
            params=params,
        )

    data = response.json()
    if data is None:
        return None
    if isinstance(data, list):
        return data[0] if data else None
    raise APIClientError("Unexpected positions response shape", payload=data)


async def _get_location(
    *,
    location_term: str,
    settings: Settings,
    locale: str,
) -> Optional[dict[str, Any]]:
    """
    Get position object for a location name.
    Matches the described TS/Python behavior: try full term, then city part before comma.
    """
    # Try full location term first
    base = await _get_location_base(term=location_term, settings=settings, locale=locale)
    if base and base.get("positionId"):
        return base

    # Fallback: try just the city part (before comma)
    city_term = location_term.split(",", 1)[0].strip()
    if not city_term or city_term == location_term:
        return base
    base_city = await _get_location_base(term=city_term, settings=settings, locale=locale)
    if base_city and base_city.get("positionId"):
        return base_city
    return None


async def resolve_positions(
    payload: PositionLookupRequest, settings: Optional[Settings] = None
) -> PositionResolution:
    settings = settings or get_settings()
    request_body = payload.model_dump(exclude_none=True)
    if not request_body:
        raise APIClientError("No locations supplied for position resolution")

    # Prefer the positions suggester style endpoint if configured.
    if settings.positions_service_url:
        locale = "en"

        origin_obj = None
        destination_obj = None
        if payload.origin:
            origin_obj = await _get_location(location_term=payload.origin, settings=settings, locale=locale)
        if payload.destination:
            destination_obj = await _get_location(
                location_term=payload.destination, settings=settings, locale=locale
            )

        return PositionResolution(
            origin_id=str(origin_obj.get("positionId")) if origin_obj and origin_obj.get("positionId") else None,
            destination_id=str(destination_obj.get("positionId"))
            if destination_obj and destination_obj.get("positionId")
            else None,
            raw={"origin": origin_obj, "destination": destination_obj},
        )
