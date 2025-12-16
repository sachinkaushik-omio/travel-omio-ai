from __future__ import annotations

from app.tools.date_resolver import date_resolver_tool
from app.tools.positions import resolve_positions_tool
from app.tools.tickets import discover_tickets_tool


def get_tools() -> list:
    return [date_resolver_tool, discover_tickets_tool, resolve_positions_tool]

