from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.graph.state import ConversationCheckpoint, ConversationMetadata, MessageRole, ChatMessage


pytestmark = pytest.mark.asyncio


async def test_list_conversations_empty(async_client, fake_store):
    resp = await async_client.get("/chat/conversations")
    assert resp.status_code == 200
    data = resp.json()
    assert data == {"conversations": []}


async def test_list_conversations_returns_summaries_sorted_and_limited(async_client, fake_store):
    # Newer updated_at should come first (descending).
    old = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c_old",
            title="Old",
            updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        ),
        messages=[],
    )
    new = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c_new",
            title="New",
            updated_at=datetime(2025, 2, 1, tzinfo=timezone.utc),
        ),
        messages=[],
    )
    fake_store.checkpoints["c_old"] = old
    fake_store.checkpoints["c_new"] = new

    resp = await async_client.get("/chat/conversations?limit=1")
    assert resp.status_code == 200
    conversations = resp.json()["conversations"]
    assert len(conversations) == 1
    assert conversations[0]["conversation_id"] == "c_new"
    assert conversations[0]["message_count"] == 0


async def test_rename_conversation_success(async_client, fake_store):
    fake_store.checkpoints["c1"] = ConversationCheckpoint(
        metadata=ConversationMetadata(conversation_id="c1", title="Before"),
        messages=[],
    )

    resp = await async_client.patch("/chat/conversations/c1", json={"title": "After"})
    assert resp.status_code == 200
    assert resp.json() == {"conversation_id": "c1", "title": "After"}
    assert fake_store.checkpoints["c1"].metadata.title == "After"


async def test_rename_conversation_not_found(async_client, fake_store):
    resp = await async_client.patch("/chat/conversations/missing", json={"title": "X"})
    assert resp.status_code == 404


async def test_delete_conversation_success(async_client, fake_store):
    fake_store.checkpoints["c1"] = ConversationCheckpoint(
        metadata=ConversationMetadata(conversation_id="c1", title="T"),
        messages=[],
    )

    resp = await async_client.delete("/chat/conversations/c1")
    assert resp.status_code == 200
    assert resp.json() == {"deleted": True, "conversation_id": "c1"}
    assert "c1" not in fake_store.checkpoints


async def test_delete_conversation_not_found(async_client, fake_store):
    resp = await async_client.delete("/chat/conversations/missing")
    assert resp.status_code == 404


# ============================================================================
# User Scoping Tests
# ============================================================================


async def test_list_conversations_filtered_by_user_id(async_client, fake_store):
    """Test that list_conversations only returns conversations for the specified user."""
    user1_conv = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c1",
            user_id="user-123",
            title="User 1 Chat",
            updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        ),
        messages=[],
    )
    user2_conv = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c2",
            user_id="user-456",
            title="User 2 Chat",
            updated_at=datetime(2025, 1, 2, tzinfo=timezone.utc),
        ),
        messages=[],
    )
    fake_store.checkpoints["c1"] = user1_conv
    fake_store.checkpoints["c2"] = user2_conv

    # Request conversations for user-123
    resp = await async_client.get("/chat/conversations?user_id=user-123")
    assert resp.status_code == 200
    conversations = resp.json()["conversations"]
    
    assert len(conversations) == 1
    assert conversations[0]["conversation_id"] == "c1"
    assert conversations[0]["user_id"] == "user-123"


async def test_list_conversations_without_user_id_returns_all(async_client, fake_store):
    """Test that list_conversations without user_id returns all conversations (for backward compat)."""
    user1_conv = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c1",
            user_id="user-123",
            title="User 1 Chat",
            updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        ),
        messages=[],
    )
    user2_conv = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c2",
            user_id="user-456",
            title="User 2 Chat",
            updated_at=datetime(2025, 1, 2, tzinfo=timezone.utc),
        ),
        messages=[],
    )
    fake_store.checkpoints["c1"] = user1_conv
    fake_store.checkpoints["c2"] = user2_conv

    # Request conversations without user_id filter
    resp = await async_client.get("/chat/conversations")
    assert resp.status_code == 200
    conversations = resp.json()["conversations"]
    
    assert len(conversations) == 2


async def test_get_history_with_ownership_check(async_client, fake_store):
    """Test that get_history returns empty response if user_id doesn't match."""
    fake_store.checkpoints["c1"] = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c1",
            user_id="user-123",
            title="Private Chat"
        ),
        messages=[
            ChatMessage(role=MessageRole.USER, content="Hello")
        ],
    )

    # Request with matching user_id - should succeed
    resp = await async_client.get("/chat/history/c1?user_id=user-123")
    assert resp.status_code == 200
    data = resp.json()
    assert data["conversation_id"] == "c1"
    assert len(data["messages"]) == 1

    # Request with different user_id - should return empty
    resp = await async_client.get("/chat/history/c1?user_id=user-456")
    assert resp.status_code == 200
    data = resp.json()
    assert data["conversation_id"] == "c1"
    assert data["messages"] == []


async def test_rename_conversation_with_ownership_check(async_client, fake_store):
    """Test that rename fails if user_id doesn't match."""
    fake_store.checkpoints["c1"] = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c1",
            user_id="user-123",
            title="Original"
        ),
        messages=[],
    )

    # Rename with matching user_id - should succeed
    resp = await async_client.patch(
        "/chat/conversations/c1?user_id=user-123",
        json={"title": "Updated"}
    )
    assert resp.status_code == 200
    assert resp.json()["title"] == "Updated"

    # Rename with different user_id - should fail
    resp = await async_client.patch(
        "/chat/conversations/c1?user_id=user-456",
        json={"title": "Hacked"}
    )
    assert resp.status_code == 404
    # Verify title wasn't changed
    assert fake_store.checkpoints["c1"].metadata.title == "Updated"


async def test_delete_conversation_with_ownership_check(async_client, fake_store):
    """Test that delete fails if user_id doesn't match."""
    fake_store.checkpoints["c1"] = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c1",
            user_id="user-123",
            title="Protected"
        ),
        messages=[],
    )

    # Delete with different user_id - should fail
    resp = await async_client.delete("/chat/conversations/c1?user_id=user-456")
    assert resp.status_code == 404
    # Verify conversation still exists
    assert "c1" in fake_store.checkpoints

    # Delete with matching user_id - should succeed
    resp = await async_client.delete("/chat/conversations/c1?user_id=user-123")
    assert resp.status_code == 200
    assert "c1" not in fake_store.checkpoints


async def test_stream_user_id_consistency_validation(async_client, fake_store, fake_graph):
    """Test that continuing a conversation with different user_id is rejected."""
    from app.graph.state import SlotState
    
    # Create initial conversation for user-123
    fake_store.checkpoints["c1"] = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c1",
            user_id="user-123",
            title="Original User Chat",
            created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        ),
        slots=SlotState(),
        messages=[
            ChatMessage(role=MessageRole.USER, content="First message")
        ],
    )

    # Try to continue conversation with different user_id - should fail with 403
    resp = await async_client.post(
        "/chat/stream",
        json={
            "conversation_id": "c1",
            "user_id": "user-456",  # Different user!
            "role": "user",
            "content": "Trying to hijack conversation"
        }
    )
    assert resp.status_code == 403
    assert "different user" in resp.json()["detail"].lower()


async def test_stream_creates_new_conversation_with_user_id(async_client, fake_store, fake_graph):
    """Test that new conversation is created with provided user_id."""
    resp = await async_client.post(
        "/chat/stream",
        json={
            "user_id": "user-123",
            "role": "user",
            "content": "Start new conversation"
        }
    )
    assert resp.status_code == 200
    
    # Verify conversation was saved with correct user_id
    assert len(fake_store.saved) == 1
    saved_checkpoint = fake_store.saved[0]
    assert saved_checkpoint.metadata.user_id == "user-123"


async def test_stream_continues_conversation_with_same_user_id(async_client, fake_store, fake_graph):
    """Test that conversation can be continued with same user_id."""
    from app.graph.state import SlotState
    
    # Create initial conversation
    fake_store.checkpoints["c1"] = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="c1",
            user_id="user-123",
            title="Chat",
            created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        ),
        slots=SlotState(),
        messages=[
            ChatMessage(role=MessageRole.USER, content="First")
        ],
    )

    # Continue with same user_id - should succeed
    resp = await async_client.post(
        "/chat/stream",
        json={
            "conversation_id": "c1",
            "user_id": "user-123",  # Same user
            "role": "user",
            "content": "Second message"
        }
    )
    assert resp.status_code == 200


