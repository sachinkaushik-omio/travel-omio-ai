from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, AsyncIterator, Optional

import httpx
import pytest


@pytest.fixture(autouse=True)
def _test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Ensure importing the app doesn't fail due to missing OpenAI API key.
    We never hit the network in unit tests; we patch the graph anyway.
    """
    # In live integration runs we want to use the caller-provided API key.
    if os.environ.get("RUN_LIVE_TOOLS") == "1":
        # Keep test environment defaults unless explicitly overridden.
        if "ENVIRONMENT" not in os.environ:
            monkeypatch.setenv("ENVIRONMENT", "test")
        return

    # Default for unit tests (no network).
    if "OPENAI_API_KEY" not in os.environ:
        monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("ENVIRONMENT", "test")


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch):
    # Import lazily so env vars above apply before module import side-effects.
    from app.main import create_app

    return create_app()


@pytest.fixture
async def async_client(app) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


def iter_sse_data_lines(body_text: str) -> list[dict[str, Any]]:
    """
    Parse SSE text payload and return decoded JSON objects from `data:` lines.
    """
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


@dataclass
class FakeStore:
    checkpoints: dict[str, Any] = field(default_factory=dict)
    saved: list[Any] = field(default_factory=list)

    async def load_checkpoint(self, conversation_id: str, user_id: Optional[str] = None) -> Optional[Any]:
        checkpoint = self.checkpoints.get(conversation_id)
        if checkpoint and user_id:
            metadata = getattr(checkpoint, "metadata", None)
            if metadata and getattr(metadata, "user_id", None) != user_id:
                return None
        return checkpoint

    async def save_checkpoint(self, checkpoint: Any) -> None:
        self.saved.append(checkpoint)
        self.checkpoints[checkpoint.metadata.conversation_id] = checkpoint

    async def list_checkpoints(self, user_id: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]:
        """
        Mirror the CouchbaseStore.list_checkpoints() contract used by the API:
        return summary dicts (conversation_id/title/created_at/updated_at/message_count),
        newest updated_at first, filtered by user_id if provided.
        """
        results: list[dict[str, Any]] = []
        for checkpoint in self.checkpoints.values():
            metadata = getattr(checkpoint, "metadata", None)
            if metadata is None:
                continue
            
            # Filter by user_id if specified
            if user_id and getattr(metadata, "user_id", None) != user_id:
                continue
                
            messages = getattr(checkpoint, "messages", []) or []
            results.append(
                {
                    "conversation_id": getattr(metadata, "conversation_id", None),
                    "title": getattr(metadata, "title", None),
                    "created_at": getattr(metadata, "created_at", None),
                    "updated_at": getattr(metadata, "updated_at", None),
                    "message_count": len(messages),
                    "user_id": getattr(metadata, "user_id", None),
                }
            )

        results.sort(key=lambda x: x.get("updated_at") or "", reverse=True)
        return results[:limit]

    async def update_checkpoint_metadata(
        self, conversation_id: str, user_id: Optional[str] = None, title: Optional[str] = None
    ) -> bool:
        checkpoint = self.checkpoints.get(conversation_id)
        if checkpoint is None:
            return False
        
        # Verify ownership if user_id specified
        if user_id:
            metadata = getattr(checkpoint, "metadata", None)
            if metadata and getattr(metadata, "user_id", None) != user_id:
                return False
        
        if title is not None:
            checkpoint.metadata.title = title
        return True

    async def delete_checkpoint(self, conversation_id: str, user_id: Optional[str] = None) -> bool:
        checkpoint = self.checkpoints.get(conversation_id)
        if checkpoint is None:
            return False
        
        # Verify ownership if user_id specified
        if user_id:
            metadata = getattr(checkpoint, "metadata", None)
            if metadata and getattr(metadata, "user_id", None) != user_id:
                return False
        
        self.checkpoints.pop(conversation_id, None)
        return True


class FakeGraph:
    """
    Mimics the subset of the LangGraph compiled graph API we use:
    - astream_events(state, version="v2")
    - ainvoke(state)
    """

    def __init__(
        self,
        *,
        delta: str = "Hello",
        final: str = "Hello world",
        emit_tool_events: bool = True,
        tool_name: str = "discover_tickets",
        tool_output: Any = None,
    ) -> None:
        self.delta = delta
        self.final = final
        self.emit_tool_events = emit_tool_events
        self.tool_name = tool_name
        self.tool_output = tool_output if tool_output is not None else {"results": [{"id": "t1"}]}

    async def astream_events(self, state: dict[str, Any], version: str = "v2") -> AsyncIterator[dict[str, Any]]:
        from langchain_core.messages import AIMessage

        if self.emit_tool_events:
            yield {"event": "on_tool_start", "name": self.tool_name, "data": {"input": {}}}
            yield {"event": "on_tool_end", "name": self.tool_name, "data": {"output": self.tool_output}}

        # stream one delta
        yield {"event": "on_chat_model_stream", "data": {"chunk": SimpleNamespace(content=self.delta)}}

        # then provide final chain output state
        output = {
            "messages": [*state["messages"], AIMessage(content=self.final)],
            "slots": state["slots"],
            "metadata": state["metadata"],
        }
        yield {"event": "on_chain_end", "data": {"output": output}}

    async def ainvoke(self, state: dict[str, Any]) -> dict[str, Any]:
        from langchain_core.messages import AIMessage

        return {
            "messages": [*state["messages"], AIMessage(content=self.final)],
            "slots": state["slots"],
            "metadata": state["metadata"],
        }


@pytest.fixture
def fake_store(monkeypatch: pytest.MonkeyPatch) -> FakeStore:
    store = FakeStore()
    import app.routes.chat as chat_routes

    monkeypatch.setattr(chat_routes, "store", store, raising=True)
    return store


@pytest.fixture
def fake_graph(monkeypatch: pytest.MonkeyPatch) -> FakeGraph:
    graph = FakeGraph()
    import app.routes.chat as chat_routes

    monkeypatch.setattr(chat_routes, "graph", graph, raising=True)
    return graph


