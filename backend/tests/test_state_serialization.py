"""
Unit tests for state model serialization, particularly datetime handling.
These tests don't require external services like Couchbase.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

from app.graph.state import (
    ChatMessage,
    ConversationCheckpoint,
    ConversationMetadata,
    MessageRole,
    SlotState,
)


def test_checkpoint_model_dump_json_serializes_datetime():
    """
    Verify that model_dump(mode='json') serializes datetime objects to ISO strings.
    This is critical for Couchbase storage which requires JSON-serializable data.
    """
    now = datetime(2025, 12, 14, 10, 30, 0, tzinfo=timezone.utc)
    checkpoint = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="test-conv",
            user_id="test-user",
            created_at=now,
            updated_at=now,
        ),
        slots=SlotState(),
        messages=[],
    )

    # model_dump without mode="json" returns Python objects
    data_python = checkpoint.model_dump()
    assert isinstance(data_python["metadata"]["created_at"], datetime)
    assert isinstance(data_python["metadata"]["updated_at"], datetime)

    # model_dump with mode="json" returns JSON-serializable types
    data_json = checkpoint.model_dump(mode="json")
    assert isinstance(data_json["metadata"]["created_at"], str)
    assert isinstance(data_json["metadata"]["updated_at"], str)
    assert data_json["metadata"]["created_at"] == "2025-12-14T10:30:00Z"

    # Verify the data is actually JSON serializable
    json_str = json.dumps(data_json)
    assert "2025-12-14T10:30:00Z" in json_str


def test_checkpoint_model_dump_json_serializes_date():
    """
    Verify that model_dump(mode='json') serializes date objects in SlotState.
    """
    checkpoint = ConversationCheckpoint(
        metadata=ConversationMetadata(conversation_id="test-conv"),
        slots=SlotState(
            origin="Berlin",
            destination="Paris",
            departure_date=date(2025, 1, 15),
            return_date=date(2025, 1, 20),
        ),
        messages=[],
    )

    # model_dump without mode="json" returns Python date objects
    data_python = checkpoint.model_dump()
    assert isinstance(data_python["slots"]["departure_date"], date)
    assert isinstance(data_python["slots"]["return_date"], date)

    # model_dump with mode="json" returns strings
    data_json = checkpoint.model_dump(mode="json")
    assert isinstance(data_json["slots"]["departure_date"], str)
    assert isinstance(data_json["slots"]["return_date"], str)
    assert data_json["slots"]["departure_date"] == "2025-01-15"
    assert data_json["slots"]["return_date"] == "2025-01-20"

    # Verify the data is JSON serializable
    json_str = json.dumps(data_json)
    assert "2025-01-15" in json_str


def test_checkpoint_model_dump_json_handles_none_datetime():
    """
    Verify that None datetime values are handled correctly.
    """
    checkpoint = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="test-conv",
            created_at=None,
            updated_at=None,
        ),
        slots=SlotState(departure_date=None, return_date=None),
        messages=[],
    )

    data_json = checkpoint.model_dump(mode="json")
    assert data_json["metadata"]["created_at"] is None
    assert data_json["metadata"]["updated_at"] is None
    assert data_json["slots"]["departure_date"] is None
    assert data_json["slots"]["return_date"] is None

    # Should still be JSON serializable
    json.dumps(data_json)


def test_checkpoint_roundtrip_with_datetime():
    """
    Verify that checkpoint with datetime can be serialized to JSON and back.
    """
    now = datetime(2025, 12, 14, 10, 30, 0, tzinfo=timezone.utc)
    original = ConversationCheckpoint(
        metadata=ConversationMetadata(
            conversation_id="test-conv",
            user_id="test-user",
            title="Test Conversation",
            created_at=now,
            updated_at=now,
        ),
        slots=SlotState(
            origin="Berlin",
            destination="Paris",
            departure_date=date(2025, 1, 15),
        ),
        messages=[
            ChatMessage(role=MessageRole.USER, content="Hello"),
            ChatMessage(role=MessageRole.ASSISTANT, content="Hi there!"),
        ],
    )

    # Serialize to JSON and back
    data_json = original.model_dump(mode="json")
    json_str = json.dumps(data_json)
    parsed = json.loads(json_str)

    # Reconstruct from parsed JSON
    restored = ConversationCheckpoint.model_validate(parsed)

    # Verify restoration
    assert restored.metadata.conversation_id == "test-conv"
    assert restored.metadata.title == "Test Conversation"
    assert isinstance(restored.metadata.created_at, datetime)
    assert restored.slots.departure_date == date(2025, 1, 15)
    assert len(restored.messages) == 2
    assert restored.messages[0].content == "Hello"







