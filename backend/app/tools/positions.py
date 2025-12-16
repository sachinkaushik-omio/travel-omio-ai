from __future__ import annotations

from typing import Any, Dict, Optional

from langchain_core.tools import tool

from app.clients.positions_api import PositionResolution, resolve_positions
from app.config import Settings, get_settings
from app.schemas.tool_requests import PositionLookupRequest
from app.tools.errors import ToolExecutionError


def _resolve_settings(settings: Optional[Settings] = None) -> Settings:
    return settings or get_settings()


@tool("resolve_positions", return_direct=False)
async def resolve_positions_tool(
    request: PositionLookupRequest, settings: Optional[Settings] = None
) -> Dict[str, Any]:
    """
    Resolve origin/destination names to backend position IDs required for search.
    """
    settings = _resolve_settings(settings)
    try:
        resolution: PositionResolution = await resolve_positions(request, settings=settings)
        return resolution.model_dump(mode='json')
    except Exception as exc:  # noqa: BLE001
        raise ToolExecutionError(f"resolve_positions failed: {exc}") from exc

