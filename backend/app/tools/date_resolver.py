from __future__ import annotations

from typing import Any, Dict

from langchain_core.tools import tool

from app.graph.date_resolver import resolve_date
from app.schemas.tool_requests import DateResolverRequest
from app.tools.errors import ToolExecutionError


@tool("date_resolver", return_direct=False)
def date_resolver_tool(request: DateResolverRequest) -> Dict[str, Any]:
    """
    Resolve relative date phrases into concrete ISO dates (YYYY-MM-DD) using an LLM.
    
    This tool uses an LLM with structured output to flexibly parse natural language
    date references and convert them to concrete dates, considering the user's timezone
    and current datetime context.
    
    Common patterns (examples, not exhaustive):
    - "today", "tomorrow"
    - "this week", "this weekend", "next week"
    - "end of month", "next month", "March"
    - "in N days" (e.g., "in 3 days")
    - "in N weeks" (e.g., "in 2 weeks")
    - "next Monday/Friday" (or any weekday, with abbreviations)
    - Explicit ISO dates: "YYYY-MM-DD" (e.g., "2025-12-25")
    
    The LLM can handle variations, typos, and context that rigid patterns cannot.
    
    Returns unresolved for:
    - Time-only references: "tonight", "tomorrow afternoon"
    - Past dates: "yesterday", "last week"
    - Vague terms: "soon", "later", "sometime"
    
    Returns:
    - start_date: ISO date string or null
    - end_date: ISO date string or null (for ranges)
    - resolution_type: "single_date" | "date_range" | "unresolved"
    - needs_clarification: bool (true if user should pick specific date from range)
    - clarification_question: str (suggested question for user)
    - interpretation_used: interpretation strategy used
    - timezone_used: timezone used for resolution
    """
    try:
        response = resolve_date(request)
        return response.model_dump(mode='json')
    except Exception as exc:  # noqa: BLE001
        raise ToolExecutionError(f"date_resolver failed: {exc}") from exc

