from __future__ import annotations

import json
import logging
from datetime import date as date_type, datetime, timezone
from typing import Any, List, Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from starlette.requests import Request
from sse_starlette.sse import EventSourceResponse

from app.config import Settings, get_settings
from app.graph.flow import GraphState, build_graph
from app.graph.state import (
    ChatMessage,
    ConversationCheckpoint,
    ConversationMetadata,
    MessageRole,
    SlotState,
)
from app.prompts import get_system_prompt
from app.storage.couchbase import get_couchbase_store

chat_router = APIRouter(prefix="/chat", tags=["chat"])

settings: Settings = get_settings()
store = get_couchbase_store(settings)
logger = logging.getLogger("chat")

# Build the graph lazily to avoid import-time side effects (esp. in tests).
graph: Any = None


def _get_graph():
    global graph
    if graph is None:
        graph = build_graph(settings)
    return graph


def _to_langchain_messages(chat_messages: List[ChatMessage]):
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    converted = []
    for msg in chat_messages:
        if msg.role == MessageRole.USER:
            converted.append(HumanMessage(content=msg.content))
        elif msg.role == MessageRole.ASSISTANT:
            # Restore tool_calls if present - critical for OpenAI API compliance
            if msg.tool_calls:
                converted.append(
                    AIMessage(
                        content=msg.content or "",
                        tool_calls=[
                            {
                                "id": tc.get("id"),
                                "name": tc.get("name"),
                                "args": tc.get("args") or {},
                            }
                            for tc in msg.tool_calls
                        ],
                    )
                )
            else:
                converted.append(AIMessage(content=msg.content))
        elif msg.role == MessageRole.TOOL:
            converted.append(ToolMessage(content=msg.content, tool_call_id=msg.tool_call_id or ""))
    return converted


def _to_chat_messages(messages) -> List[ChatMessage]:
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    chat_messages: List[ChatMessage] = []
    for msg in messages:
        if isinstance(msg, HumanMessage):
            chat_messages.append(ChatMessage(role=MessageRole.USER, content=msg.content))
        elif isinstance(msg, AIMessage):
            # Preserve tool_calls if present - critical for conversation history
            tool_calls = None
            if msg.tool_calls:
                tool_calls = [
                    {
                        "id": tc.get("id") or tc.get("call_id"),
                        "name": tc.get("name"),
                        "args": tc.get("args") or tc.get("arguments"),
                    }
                    for tc in msg.tool_calls
                ]
            chat_messages.append(
                ChatMessage(
                    role=MessageRole.ASSISTANT,
                    content=msg.content or "",
                    tool_calls=tool_calls,
                )
            )
        elif isinstance(msg, ToolMessage):
            chat_messages.append(
                ChatMessage(
                    role=MessageRole.TOOL,
                    content=msg.content,
                    tool_call_id=msg.tool_call_id,
                )
            )
    return chat_messages


def _ensure_system_message(messages):
    """
    Ensure each graph invocation starts with the system prompt.

    We intentionally do NOT persist SystemMessage in checkpoints (to avoid storing large
    prompt blobs in DB). Instead, we prepend it at request time for every turn.
    """
    from langchain_core.messages import SystemMessage

    if messages and isinstance(messages[0], SystemMessage):
        return messages
    return [SystemMessage(content=get_system_prompt())] + (messages or [])


def _build_context_message(metadata: ConversationMetadata) -> str:
    """
    Build dynamic context message with timezone and current UTC time.
    
    This helps the agent correctly interpret relative dates like "today", "tomorrow", 
    and "next Friday" by providing timezone context and anchor datetime.
    """
    parts = []
    
    # Add current UTC time
    current_utc = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    parts.append(f"Current UTC time: {current_utc}")
    
    # Add user timezone if available
    if metadata.timezone:
        parts.append(f"User timezone: {metadata.timezone}")
    
    return "\n".join(parts)


def _sse_event(payload: dict) -> dict:
    """Format payload for EventSourceResponse (it adds 'data:' prefix automatically)."""
    return {"data": json.dumps(payload)}


def _on_tool_start_message(tool_name: str) -> str:
    mapping = {
        "date_resolver": "Confirming your travel date...",
        "resolve_positions": "Confirming locations...",
        "discover_tickets": "Searching tickets...",
    }
    return mapping.get(tool_name, "Just a moment...")


def _on_tool_end_message(tool_name: str) -> str:
    mapping = {
        "date_resolver": "Travel date extracted.",
        "resolve_positions": "Locations extracted.",
        "discover_tickets": "Tickets fetched.",
    }
    return mapping.get(tool_name, "Done.")


def _parse_tool_output(output: Any) -> Optional[dict]:
    """
    Parse tool output from LangGraph events.

    LangGraph's on_tool_end event can return output in different formats:
    1. ToolMessage object (real LangGraph) - content is a JSON string
    2. dict (test mocks or some configurations) - direct access
    3. string (serialized JSON) - needs parsing

    Returns the parsed dict or None if parsing fails.
    """
    if output is None:
        return None

    # Case 1: ToolMessage object - content attribute contains the data
    if hasattr(output, "content"):
        content = output.content
        if isinstance(content, dict):
            return content
        if isinstance(content, str):
            try:
                return json.loads(content)
            except (json.JSONDecodeError, TypeError):
                logger.warning("Failed to parse ToolMessage content: %s", content)
                return None

    # Case 2: Already a dict
    if isinstance(output, dict):
        return output

    # Case 3: JSON string
    if isinstance(output, str):
        try:
            parsed = json.loads(output)
            if isinstance(parsed, dict):
                return parsed
        except (json.JSONDecodeError, TypeError):
            logger.warning("Failed to parse tool output string: %s", output)

    return None


def _derive_title(content: str, max_length: int = 50) -> str:
    """Derive a conversation title from the first user message."""
    # Take first line or sentence, truncate to max_length
    title = content.strip().split("\n")[0]
    # Also split on sentence endings
    for sep in [".", "?", "!"]:
        if sep in title:
            title = title.split(sep)[0] + sep
            break
    if len(title) > max_length:
        title = title[: max_length - 1].rstrip() + "…"
    return title


def _parse_tool_input(data: dict[str, Any]) -> Optional[dict]:
    """
    Extract the 'input' field from on_tool_start event data.

    LangGraph events may return input in different formats.
    """
    inp = data.get("input")
    if inp is None:
        return None
    if isinstance(inp, dict):
        return inp
    if isinstance(inp, str):
        try:
            return json.loads(inp)
        except (json.JSONDecodeError, TypeError):
            return None
    return None


def _update_slots_from_tool(
    slots: SlotState,
    tool_name: str,
    tool_input: Optional[dict],
    tool_output: Optional[dict],
) -> None:
    """
    Mutate the slots object based on tool inputs/outputs.

    - resolve_positions: sets origin, destination, origin_id, destination_id
    - date_resolver: sets departure_date (start_date) and potentially return_date
    - discover_tickets: sets positions, dates, and passenger breakdown from input args
    """
    if tool_name == "resolve_positions":
        # LangChain wraps Pydantic tool args in {"request": {...}}, extract the inner dict
        request_data = tool_input.get("request") if tool_input else None
        if not request_data and tool_input:
            # Fallback: maybe the input is already unwrapped (test scenarios)
            request_data = tool_input
        
        # Input has origin/destination text; output has origin_id/destination_id
        if request_data:
            if request_data.get("origin"):
                slots.origin = str(request_data["origin"])
            if request_data.get("destination"):
                slots.destination = str(request_data["destination"])
        if tool_output:
            if tool_output.get("origin_id"):
                slots.origin_id = str(tool_output["origin_id"])
            if tool_output.get("destination_id"):
                slots.destination_id = str(tool_output["destination_id"])

    elif tool_name == "date_resolver":
        # LangChain wraps Pydantic tool args in {"request": {...}}
        request_data = tool_input.get("request") if tool_input else None
        
        # Output has start_date/end_date as ISO strings if resolved
        if tool_output:
            start_date_str = tool_output.get("start_date")
            if start_date_str:
                try:
                    slots.departure_date = (
                        date_type.fromisoformat(start_date_str)
                        if isinstance(start_date_str, str)
                        else start_date_str
                    )
                except (ValueError, TypeError):
                    pass
            # If we get an end_date and we don't have a return_date, treat it as return (edge case)
            # Usually date_resolver returns a range for "this week"; the LLM picks a single date.

    elif tool_name == "discover_tickets":
        # LangChain wraps Pydantic tool args in {"request": {...}}
        request_data = tool_input.get("request") if tool_input else None
        if not request_data and tool_input:
            # Fallback: maybe the input is already unwrapped
            request_data = tool_input
        
        # Input is SearchRequest-like dict with all the search params
        if request_data:
            if request_data.get("origin_id"):
                slots.origin_id = str(request_data["origin_id"])
            if request_data.get("destination_id"):
                slots.destination_id = str(request_data["destination_id"])
            dep_date_str = request_data.get("departure_date")
            if dep_date_str:
                try:
                    slots.departure_date = (
                        date_type.fromisoformat(dep_date_str)
                        if isinstance(dep_date_str, str)
                        else dep_date_str
                    )
                except (ValueError, TypeError):
                    pass
            ret_date_str = request_data.get("return_date")
            if ret_date_str:
                try:
                    slots.return_date = (
                        date_type.fromisoformat(ret_date_str)
                        if isinstance(ret_date_str, str)
                        else ret_date_str
                    )
                except (ValueError, TypeError):
                    pass
            # Passenger breakdown
            if "adults" in request_data:
                try:
                    slots.adults = int(request_data["adults"])
                except (ValueError, TypeError):
                    pass
            if "children" in request_data:
                try:
                    slots.children = int(request_data["children"])
                except (ValueError, TypeError):
                    pass
            if "infants" in request_data:
                try:
                    slots.infants = int(request_data["infants"])
                except (ValueError, TypeError):
                    pass


class ChatRequest(ChatMessage):
    conversation_id: Optional[str] = None
    user_id: Optional[str] = None
    timezone: Optional[str] = None
    role: MessageRole = MessageRole.USER

    class Config:
        json_schema_extra = {
            "example": {
                "conversation_id": None,
                "user_id": "user-123",
                "timezone": "America/Los_Angeles",
                "role": "user",
                "content": "Find me tickets from Berlin to Paris next Friday.",
            }
        }


@chat_router.post("/stream")
async def stream_chat(payload: ChatRequest, request: Request):
    if payload.role != MessageRole.USER:
        raise HTTPException(status_code=400, detail="Only user messages can start a turn.")

    conversation_id = payload.conversation_id or str(uuid4())
    now = datetime.now(timezone.utc)

    # Load existing checkpoint (no user_id check on load for stream - we allow continuing any conversation)
    # but we verify user_id consistency below
    checkpoint = await store.load_checkpoint(conversation_id)
    if checkpoint:
        base_messages = _to_langchain_messages(checkpoint.messages)
        slots = checkpoint.slots
        metadata = checkpoint.metadata
        
        # Verify user_id consistency: once a conversation is created with a user_id,
        # subsequent turns should use the same user_id (or None if anonymous)
        if payload.user_id and metadata.user_id and payload.user_id != metadata.user_id:
            raise HTTPException(
                status_code=403,
                detail="Cannot continue conversation owned by different user"
            )
        
        # Update the updated_at timestamp and timezone if provided
        metadata.updated_at = now
        if payload.timezone:
            metadata.timezone = payload.timezone
    else:
        base_messages = []
        slots = SlotState()
        metadata = ConversationMetadata(
            conversation_id=conversation_id,
            user_id=payload.user_id,
            timezone=payload.timezone,
            created_at=now,
            updated_at=now,
            title=_derive_title(payload.content),
        )

    # Always start the turn with the system prompt so the agent follows "minimal questions"
    # and tool-usage guidance across *all* turns (not just the first turn).
    base_messages = _ensure_system_message(base_messages)
    
    # Inject dynamic context (timezone + current UTC time) as a separate SystemMessage
    # so the agent can correctly resolve relative dates like "today", "tomorrow", etc.
    from langchain_core.messages import SystemMessage
    context_message = _build_context_message(metadata)
    base_messages.insert(1, SystemMessage(content=context_message))

    base_messages.append(_to_langchain_messages([payload])[0])

    state: GraphState = {
        "messages": base_messages,
        "slots": slots,
        "metadata": metadata,
    }

    async def event_generator():
        result_state: Optional[GraphState] = None
        assistant_accumulated: str = ""
        # Track tool inputs so we can pair them with outputs in on_tool_end
        pending_tool_inputs: dict[str, Optional[dict]] = {}
        # Track active tools to filter out JSON tool outputs from the stream
        active_tools: set[str] = set()
        # Buffer to detect and filter JSON tool outputs
        json_buffer: str = ""
        in_json_output: bool = False

        def _is_tool_output_json(text: str) -> bool:
            """Check if text looks like a tool output JSON (starts with { and has tool output keys)."""
            stripped = text.strip()
            if not stripped.startswith("{"):
                return False
            # Check for common tool output field patterns
            tool_output_markers = [
                '"start_date"', '"end_date"', '"resolution_type"',  # date_resolver
                '"origin_id"', '"destination_id"',  # resolve_positions  
                '"results"', '"total_count"',  # discover_tickets
                '"needs_clarification"', '"matched_pattern"',
            ]
            return any(marker in stripped for marker in tool_output_markers)

        try:
            g = _get_graph()
            async for event in g.astream_events(state, version="v2"):
                if await request.is_disconnected():
                    logger.info("Client disconnected for conversation %s", conversation_id)
                    return

                kind = event.get("event")
                data: dict[str, Any] = event.get("data") or {}
                tool_name = str(event.get("name") or data.get("name") or "")

                if kind == "on_chat_model_stream":
                    chunk = data.get("chunk")
                    content = getattr(chunk, "content", None)
                    if content:
                        content_str = str(content)
                        
                        # If we're in active tool execution phase, buffer content to detect JSON
                        if active_tools:
                            json_buffer += content_str
                            # Check if buffer starts with { - potential JSON tool output
                            if json_buffer.strip().startswith("{"):
                                in_json_output = True
                            
                            # If we're in JSON output mode, keep buffering until we see }
                            if in_json_output:
                                # Don't stream - we're buffering potential tool output
                                if "}" in json_buffer and json_buffer.count("{") <= json_buffer.count("}"):
                                    # JSON object complete - check if it's tool output
                                    if _is_tool_output_json(json_buffer):
                                        # Discard this JSON - it's tool output, not user-facing content
                                        logger.debug("Filtered tool output JSON from stream: %s...", json_buffer[:100])
                                    else:
                                        # Not tool output - stream it
                                        assistant_accumulated += json_buffer
                                        yield _sse_event(
                                            {
                                                "type": "assistant_delta",
                                                "conversation_id": conversation_id,
                                                "delta": json_buffer,
                                            }
                                        )
                                    json_buffer = ""
                                    in_json_output = False
                                continue
                            else:
                                # Not JSON - flush buffer and stream normally
                                if json_buffer:
                                    assistant_accumulated += json_buffer
                                    yield _sse_event(
                                        {
                                            "type": "assistant_delta",
                                            "conversation_id": conversation_id,
                                            "delta": json_buffer,
                                        }
                                    )
                                    json_buffer = ""
                                continue
                        
                        # No active tools - stream normally
                        assistant_accumulated += content_str
                        yield _sse_event(
                            {
                                "type": "assistant_delta",
                                "conversation_id": conversation_id,
                                "delta": content,
                            }
                        )

                if kind == "on_tool_start" and tool_name:
                    # Track this tool as active for JSON filtering
                    active_tools.add(tool_name)
                    
                    # Capture tool input for later slot update
                    tool_input = _parse_tool_input(data)
                    pending_tool_inputs[tool_name] = tool_input

                    yield _sse_event(
                        {
                            "type": "tool_start",
                            "conversation_id": conversation_id,
                            "tool_name": tool_name,
                            "message": _on_tool_start_message(tool_name),
                        }
                    )

                if kind == "on_tool_end" and tool_name:
                    # Remove from active tools
                    active_tools.discard(tool_name)
                    # Always clear the buffer when a tool ends - any content buffered
                    # during tool execution is internal tool output, not user-facing
                    if json_buffer.strip():
                        logger.debug("Cleared tool output buffer on tool end: %s...", json_buffer[:100])
                    json_buffer = ""
                    in_json_output = False
                    # Generic tool end event for UI progress.
                    yield _sse_event(
                        {
                            "type": "tool_end",
                            "conversation_id": conversation_id,
                            "tool_name": tool_name,
                            "message": _on_tool_end_message(tool_name),
                        }
                    )

                    # Emit structured tool results for the UI based on tool type.
                    parsed_output = _parse_tool_output(data.get("output"))

                    # Update slots from tool input/output
                    tool_input = pending_tool_inputs.pop(tool_name, None)
                    _update_slots_from_tool(slots, tool_name, tool_input, parsed_output)

                    if tool_name == "discover_tickets":
                        results = parsed_output.get("results") if parsed_output else None
                        yield _sse_event(
                            {
                                "type": "ticket_results",
                                "conversation_id": conversation_id,
                                "results": results if isinstance(results, list) else [],
                                "slots": slots.model_dump(mode="json"),
                            }
                        )

                # Capture final graph output state when available.
                if kind == "on_chain_end":
                    output = data.get("output")
                    if isinstance(output, dict) and "messages" in output:
                        result_state = output  # type: ignore[assignment]

        except Exception as exc:  # noqa: BLE001
            logger.exception("Streaming turn failed for conversation %s", conversation_id)
            yield _sse_event(
                {
                    "type": "error",
                    "conversation_id": conversation_id,
                    "message": str(exc),
                }
            )
            return

        if result_state is None:
            # Fallback: ensure we have a coherent checkpoint even if we couldn't capture the final state via events.
            result_state = await _get_graph().ainvoke(state)

        # Save the mutated slots (not result_state["slots"]) so tool-derived data persists.
        new_checkpoint = ConversationCheckpoint(
            metadata=metadata,
            slots=slots,
            messages=_to_chat_messages(result_state["messages"]),
            pending_tool_calls=[],
            tool_results=[],
        )
        await store.save_checkpoint(new_checkpoint)
        logger.info("Turn completed for conversation %s", conversation_id)

        # Emit a final assistant message event so clients can finalize the in-progress bubble.
        yield _sse_event(
            {
                "type": "assistant_message",
                "conversation_id": conversation_id,
                "content": assistant_accumulated,
                "title": metadata.title,
            }
        )

        yield _sse_event(
            {
                "type": "stream_end",
                "conversation_id": conversation_id,
                "finish_reason": "stop",
                "title": metadata.title,
            }
        )

    return EventSourceResponse(
        event_generator(),
        ping=15,
        headers={
            "Cache-Control": "no-cache",
            # Prevent buffering when running behind certain reverse proxies (e.g., nginx).
            "X-Accel-Buffering": "no",
        },
    )


@chat_router.get("/history/{conversation_id}")
async def get_history(conversation_id: str, user_id: Optional[str] = None):
    """
    Get conversation history by ID.
    
    Args:
        conversation_id: The conversation ID to retrieve
        user_id: Optional user ID to verify ownership
        
    Returns:
        The conversation checkpoint if found and owned by user, empty response otherwise
    """
    checkpoint = await store.load_checkpoint(conversation_id, user_id=user_id)
    if not checkpoint:
        return {"conversation_id": conversation_id, "messages": [], "slots": None}
    return checkpoint.model_dump(mode='json')


# ============================================================================
# Conversation Management Endpoints
# ============================================================================


@chat_router.get("/conversations")
async def list_conversations(user_id: Optional[str] = None, limit: int = 50):
    """
    List conversations, sorted by most recently updated first.
    
    Args:
        user_id: Optional user ID to filter conversations by owner
        limit: Maximum number of conversations to return
        
    Returns:
        List of conversation summaries (filtered by user_id if provided)
    """
    conversations = await store.list_checkpoints(user_id=user_id, limit=limit)
    return {"conversations": conversations}


class RenameRequest(BaseModel):
    title: str

    class Config:
        json_schema_extra = {"example": {"title": "Trip to Paris planning"}}


@chat_router.patch("/conversations/{conversation_id}")
async def rename_conversation(conversation_id: str, payload: RenameRequest, user_id: Optional[str] = None):
    """
    Rename a conversation by updating its title.
    
    Args:
        conversation_id: The conversation ID to rename
        payload: The new title
        user_id: Optional user ID to verify ownership
        
    Returns:
        The updated conversation metadata
        
    Raises:
        HTTPException: 404 if conversation not found or not owned by user
    """
    success = await store.update_checkpoint_metadata(
        conversation_id=conversation_id, user_id=user_id, title=payload.title
    )
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found or access denied")
    return {"conversation_id": conversation_id, "title": payload.title}


@chat_router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, user_id: Optional[str] = None):
    """
    Delete a conversation and all its history.
    
    Args:
        conversation_id: The conversation ID to delete
        user_id: Optional user ID to verify ownership
        
    Returns:
        Confirmation of deletion
        
    Raises:
        HTTPException: 404 if conversation not found or not owned by user
    """
    success = await store.delete_checkpoint(conversation_id, user_id=user_id)
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found or access denied")
    return {"deleted": True, "conversation_id": conversation_id}
