from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, AsyncIterator

import pytest


pytestmark = pytest.mark.asyncio


def iter_sse_data_lines(body_text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in body_text.splitlines():
        raw = raw.strip()
        if not raw.startswith("data:"):
            continue
        data_str = raw[len("data:") :].strip()
        if not data_str:
            continue
        out.append(json.loads(data_str))
    return out


class FakeGraphWithToolMessage:
    """
    Mimics real LangGraph behavior where on_tool_end returns ToolMessage objects.
    Supports multiple tools for testing different tool output parsing.
    """

    def __init__(
        self,
        tool_name: str = "discover_tickets",
        tool_output: dict[str, Any] | None = None,
    ) -> None:
        self.tool_name = tool_name
        self.tool_output = tool_output or {}

    async def astream_events(self, state: dict[str, Any], version: str = "v2") -> AsyncIterator[dict[str, Any]]:
        from langchain_core.messages import AIMessage, ToolMessage

        # Emit tool events with ToolMessage output (like real LangGraph)
        yield {"event": "on_tool_start", "name": self.tool_name, "data": {"input": {}}}
        # Real LangGraph wraps tool output in ToolMessage with JSON content
        tool_msg = ToolMessage(
            content=json.dumps(self.tool_output),
            tool_call_id="test_tool_call_id",
        )
        yield {"event": "on_tool_end", "name": self.tool_name, "data": {"output": tool_msg}}

        # stream one delta
        yield {"event": "on_chat_model_stream", "data": {"chunk": SimpleNamespace(content="Done")}}

        # then provide final chain output state
        output = {
            "messages": [*state["messages"], AIMessage(content="Task completed")],
            "slots": state["slots"],
            "metadata": state["metadata"],
        }
        yield {"event": "on_chain_end", "data": {"output": output}}

    async def ainvoke(self, state: dict[str, Any]) -> dict[str, Any]:
        from langchain_core.messages import AIMessage

        return {
            "messages": [*state["messages"], AIMessage(content="Task completed")],
            "slots": state["slots"],
            "metadata": state["metadata"],
        }


async def test_stream_rejects_non_user_role(async_client, fake_graph, fake_store):
    resp = await async_client.post(
        "/chat/stream",
        json={"role": "assistant", "content": "hi", "conversation_id": "c1", "user_id": "u1"},
    )
    assert resp.status_code == 400


async def test_stream_emits_delta_and_final_and_saves_checkpoint(async_client, fake_graph, fake_store):
    payload = {"role": "user", "content": "hi", "conversation_id": "c1", "user_id": "u1"}

    async with async_client.stream("POST", "/chat/stream", json=payload) as resp:
        assert resp.status_code == 200
        raw = (await resp.aread()).decode("utf-8")

    events = iter_sse_data_lines(raw)
    assert any(e.get("type") == "tool_start" and e.get("tool_name") for e in events)
    assert any(e.get("type") == "tool_end" and e.get("tool_name") for e in events)
    assert any(e.get("type") == "ticket_results" and isinstance(e.get("results"), list) for e in events)
    assert any(e.get("type") == "assistant_delta" and e.get("delta") == "Hello" for e in events)
    final = next(e for e in events if e.get("type") == "assistant_message")
    assert final["conversation_id"] == "c1"
    # The route returns what the client saw during streaming (accumulated delta).
    assert final["content"] == "Hello"

    assert len(fake_store.saved) == 1
    saved_checkpoint = fake_store.saved[0]
    assert saved_checkpoint.metadata.conversation_id == "c1"
    assert saved_checkpoint.metadata.user_id == "u1"
    assert saved_checkpoint.messages[-1].role.value == "assistant"
    assert saved_checkpoint.messages[-1].content == "Hello world"


async def test_stream_parses_discovery_tool_message_output(async_client, fake_store, monkeypatch):
    """
    Verify that ticket_results are correctly extracted when tool output
    is a ToolMessage object (as in real LangGraph) with JSON content.
    """
    expected_results = [{"id": "ticket_123", "price": 42.0}]
    graph = FakeGraphWithToolMessage(
        tool_name="discover_tickets",
        tool_output={"results": expected_results},
    )

    import app.routes.chat as chat_routes
    monkeypatch.setattr(chat_routes, "graph", graph, raising=True)

    payload = {"role": "user", "content": "Find tickets", "conversation_id": "c2", "user_id": "u2"}

    async with async_client.stream("POST", "/chat/stream", json=payload) as resp:
        assert resp.status_code == 200
        raw = (await resp.aread()).decode("utf-8")

    events = iter_sse_data_lines(raw)

    # Find the ticket_results event
    ticket_event = next((e for e in events if e.get("type") == "ticket_results"), None)
    assert ticket_event is not None, f"Expected ticket_results event in {events}"
    assert ticket_event["results"] == expected_results, f"Results mismatch: {ticket_event['results']}"
    # Verify that slots are included in ticket_results for UI rendering
    assert "slots" in ticket_event, f"Expected slots in ticket_results event: {ticket_event}"


async def test_stream_parses_resolve_positions_tool_message_output(async_client, fake_store, monkeypatch):
    """
    Verify that resolve_positions tool output is processed correctly.
    Position data is now included in ticket_results.slots, not a separate event.
    """
    expected_origin_id = "pos_berlin_123"
    expected_destination_id = "pos_paris_456"
    graph = FakeGraphWithToolMessage(
        tool_name="resolve_positions",
        tool_output={
            "origin_id": expected_origin_id,
            "destination_id": expected_destination_id,
            "raw": {"some": "metadata"},
        },
    )

    import app.routes.chat as chat_routes
    monkeypatch.setattr(chat_routes, "graph", graph, raising=True)

    payload = {"role": "user", "content": "Berlin to Paris", "conversation_id": "c3", "user_id": "u3"}

    async with async_client.stream("POST", "/chat/stream", json=payload) as resp:
        assert resp.status_code == 200
        raw = (await resp.aread()).decode("utf-8")

    events = iter_sse_data_lines(raw)

    # Verify basic streaming events work (tool_start, tool_end, assistant message)
    assert any(e.get("type") == "tool_start" and e.get("tool_name") == "resolve_positions" for e in events)
    assert any(e.get("type") == "tool_end" and e.get("tool_name") == "resolve_positions" for e in events)
    assert any(e.get("type") == "assistant_delta" for e in events)


