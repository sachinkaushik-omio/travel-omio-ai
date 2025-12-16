import pytest

from app.graph.state import (
    ChatMessage,
    ConversationCheckpoint,
    ConversationMetadata,
    MessageRole,
    SlotState,
)


pytestmark = pytest.mark.asyncio


async def test_history_empty(async_client, fake_store):
    resp = await async_client.get("/chat/history/does-not-exist")
    assert resp.status_code == 200
    data = resp.json()
    assert data["conversation_id"] == "does-not-exist"
    assert data["messages"] == []
    assert data["slots"] is None


async def test_history_returns_checkpoint(async_client, fake_store):
    conversation_id = "conv-1"
    checkpoint = ConversationCheckpoint(
        metadata=ConversationMetadata(conversation_id=conversation_id, user_id="user-1"),
        slots=SlotState(origin="Berlin", destination="Paris"),
        messages=[
            ChatMessage(role=MessageRole.USER, content="hi"),
            ChatMessage(role=MessageRole.ASSISTANT, content="hello"),
        ],
    )
    fake_store.checkpoints[conversation_id] = checkpoint

    resp = await async_client.get(f"/chat/history/{conversation_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["metadata"]["conversation_id"] == conversation_id
    assert [m["role"] for m in data["messages"]] == ["user", "assistant"]
    assert data["slots"]["origin"] == "Berlin"

