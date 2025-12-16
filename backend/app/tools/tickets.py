from __future__ import annotations

from typing import Any, Dict, List, Optional

from langchain_core.tools import tool

from app.clients.search_api import TicketOption, search_tickets
from app.config import Settings, get_settings
from app.schemas.tool_requests import SearchRequest
from app.tools.errors import ToolExecutionError


def _resolve_settings(settings: Optional[Settings] = None) -> Settings:
    return settings or get_settings()


@tool("discover_tickets", return_direct=False)
async def discover_tickets_tool(
    request: SearchRequest, settings: Optional[Settings] = None
) -> Dict[str, Any]:
    """
    Search for ticket options given normalized position IDs and dates.
    """
    settings = _resolve_settings(settings)
    try:
        results: List[TicketOption] = await search_tickets(request, settings=settings)
        
        # Generate summary that includes search parameters and guides refinement
        origin_display = request.origin or request.origin_id
        destination_display = request.destination or request.destination_id
        
        # Build passenger summary
        passenger_parts = [f"{request.adults} adult{'s' if request.adults > 1 else ''}"]
        if request.children > 0:
            passenger_parts.append(f"{request.children} child{'ren' if request.children > 1 else ''}")
        if request.infants > 0:
            passenger_parts.append(f"{request.infants} infant{'s' if request.infants > 1 else ''}")
        passenger_summary = ", ".join(passenger_parts)
        
        # Build trip type
        trip_type = "round-trip" if request.return_date else "one-way"
        
        if len(results) == 0:
            summary = (
                f"Searched {origin_display} → {destination_display} for {request.departure_date.isoformat()}, "
                f"{trip_type}, {passenger_summary}. No tickets found. Try different dates or nearby locations?"
            )
        else:
            # Count tickets by mode for variety acknowledgment
            mode_counts = {}
            for ticket in results:
                mode = ticket.travel_mode or "unknown"
                mode_counts[mode] = mode_counts.get(mode, 0) + 1
            
            modes_available = list(mode_counts.keys())
            if len(modes_available) > 1:
                mode_hint = f"across {', '.join(modes_available)}"
            elif modes_available:
                mode_hint = f"({modes_available[0]})"
            else:
                mode_hint = ""
            
            summary = (
                f"Searched {origin_display} → {destination_display} for {request.departure_date.isoformat()}, "
                f"{trip_type}, {passenger_summary}. Found {len(results)} option(s) {mode_hint} in the cards above. "
                f"Click on price button to know more and book."
            )
        
        return {
            "results": [ticket.model_dump(mode='json') for ticket in results],
            "summary": summary
        }
    except Exception as exc:  # noqa: BLE001
        raise ToolExecutionError(f"search_tickets failed: {exc}") from exc

