from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import uuid4

import pytest

from app.config import Settings
from app.graph.state import (
    ChatMessage,
    ConversationCheckpoint,
    ConversationMetadata,
    MessageRole,
    SlotState,
)
from app.storage.couchbase import CouchbaseStore


pytestmark = [pytest.mark.asyncio, pytest.mark.integration]


def _make_store() -> CouchbaseStore:
    """Create a CouchbaseStore for testing."""
    settings = Settings(
        _env_file=None,
        couchbase_connection_string="couchbase://localhost",
        couchbase_username="admin",
        couchbase_password="password",
        couchbase_bucket="travel_chat",
    )
    return CouchbaseStore(settings)


async def test_couchbase_store_roundtrip_save_and_load():
    """
    Requires a running Couchbase instance (e.g. `docker compose up -d couchbase`).
    Uses unique conversation IDs per test to avoid cross-test interference.
    """
    store = _make_store()
    conv_id = f"conv-it-{uuid4().hex}"
    try:
        checkpoint = ConversationCheckpoint(
            metadata=ConversationMetadata(conversation_id=conv_id, user_id="user-it"),
            slots=SlotState(origin="Berlin", destination="Paris"),
            messages=[
                ChatMessage(role=MessageRole.USER, content="hi"),
                ChatMessage(role=MessageRole.ASSISTANT, content="hello"),
            ],
        )

        try:
            await store.save_checkpoint(checkpoint)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"Couchbase not reachable on localhost ({exc})")

        loaded = await store.load_checkpoint(conv_id)
        assert loaded is not None
        assert loaded.metadata.conversation_id == conv_id
        assert loaded.metadata.user_id == "user-it"
        assert loaded.slots.origin == "Berlin"
        assert [m.role for m in loaded.messages] == [MessageRole.USER, MessageRole.ASSISTANT]
        assert [m.content for m in loaded.messages] == ["hi", "hello"]

        # Cleanup
        await store.delete_checkpoint(conv_id)
    finally:
        await store.close()


async def test_couchbase_store_datetime_serialization():
    """
    Verify that datetime fields in metadata are properly serialized to JSON
    and can be deserialized back to datetime objects.
    """
    store = _make_store()
    conv_id = f"conv-datetime-{uuid4().hex}"
    try:
        now = datetime.now(timezone.utc)
        checkpoint = ConversationCheckpoint(
            metadata=ConversationMetadata(
                conversation_id=conv_id,
                user_id="user-datetime",
                title="Test with datetime",
                created_at=now,
                updated_at=now,
            ),
            slots=SlotState(
                origin="Munich",
                destination="Vienna",
                departure_date=date(2025, 1, 15),
                return_date=date(2025, 1, 20),
            ),
            messages=[ChatMessage(role=MessageRole.USER, content="datetime test")],
        )

        try:
            await store.save_checkpoint(checkpoint)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"Couchbase not reachable on localhost ({exc})")

        loaded = await store.load_checkpoint(conv_id)
        assert loaded is not None
        assert loaded.metadata.created_at is not None
        assert loaded.metadata.updated_at is not None
        # Pydantic parses ISO strings back to datetime
        assert isinstance(loaded.metadata.created_at, datetime)
        assert isinstance(loaded.metadata.updated_at, datetime)
        # Verify date fields in slots
        assert loaded.slots.departure_date == date(2025, 1, 15)
        assert loaded.slots.return_date == date(2025, 1, 20)

        # Cleanup
        await store.delete_checkpoint(conv_id)
    finally:
        await store.close()


async def test_couchbase_store_load_nonexistent_returns_none():
    """
    Verify that loading a non-existent checkpoint returns None
    (tests DocumentNotFoundException handling).
    """
    store = _make_store()
    conv_id = f"conv-exists-{uuid4().hex}"
    try:
        try:
            # First ensure we can connect by saving something
            checkpoint = ConversationCheckpoint(
                metadata=ConversationMetadata(conversation_id=conv_id),
                messages=[],
            )
            await store.save_checkpoint(checkpoint)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"Couchbase not reachable on localhost ({exc})")

        # Now try to load a non-existent conversation
        loaded = await store.load_checkpoint("does-not-exist")
        assert loaded is None

        # Cleanup
        await store.delete_checkpoint(conv_id)
    finally:
        await store.close()


async def test_couchbase_store_update_existing_checkpoint():
    """
    Verify that saving a checkpoint twice updates the existing document.
    """
    store = _make_store()
    conv_id = f"conv-update-{uuid4().hex}"
    try:
        checkpoint_v1 = ConversationCheckpoint(
            metadata=ConversationMetadata(
                conversation_id=conv_id,
                title="Version 1",
                created_at=datetime.now(timezone.utc),
            ),
            messages=[ChatMessage(role=MessageRole.USER, content="first message")],
        )

        try:
            await store.save_checkpoint(checkpoint_v1)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"Couchbase not reachable on localhost ({exc})")

        # Update with new message
        checkpoint_v2 = ConversationCheckpoint(
            metadata=ConversationMetadata(
                conversation_id=conv_id,
                title="Version 2",
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            ),
            messages=[
                ChatMessage(role=MessageRole.USER, content="first message"),
                ChatMessage(role=MessageRole.ASSISTANT, content="response"),
            ],
        )
        await store.save_checkpoint(checkpoint_v2)

        loaded = await store.load_checkpoint(conv_id)
        assert loaded is not None
        assert loaded.metadata.title == "Version 2"
        assert len(loaded.messages) == 2

        # Cleanup
        await store.delete_checkpoint(conv_id)
    finally:
        await store.close()


async def test_couchbase_store_delete_nonexistent_returns_false():
    """
    Verify that deleting a non-existent checkpoint returns False
    (tests DocumentNotFoundException handling in delete_checkpoint).
    """
    store = _make_store()
    conv_id = f"conv-del-{uuid4().hex}"
    try:
        try:
            # Ensure we can connect
            checkpoint = ConversationCheckpoint(
                metadata=ConversationMetadata(conversation_id=conv_id),
                messages=[],
            )
            await store.save_checkpoint(checkpoint)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"Couchbase not reachable on localhost ({exc})")

        result = await store.delete_checkpoint("does-not-exist")
        assert result is False

        # Cleanup
        await store.delete_checkpoint(conv_id)
    finally:
        await store.close()


async def test_couchbase_store_update_metadata_nonexistent_returns_false():
    """
    Verify that updating metadata for a non-existent checkpoint returns False
    (tests DocumentNotFoundException handling in update_checkpoint_metadata).
    """
    store = _make_store()
    conv_id = f"conv-meta-{uuid4().hex}"
    try:
        try:
            # Ensure we can connect
            checkpoint = ConversationCheckpoint(
                metadata=ConversationMetadata(conversation_id=conv_id),
                messages=[],
            )
            await store.save_checkpoint(checkpoint)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"Couchbase not reachable on localhost ({exc})")

        result = await store.update_checkpoint_metadata("does-not-exist", title="New Title")
        assert result is False

        # Cleanup
        await store.delete_checkpoint(conv_id)
    finally:
        await store.close()


async def test_couchbase_store_list_checkpoints_with_user_filter():
    """
    Test list_checkpoints with N1QL query and user filtering.
    """
    store = _make_store()
    conv_id1 = f"conv-list-a-{uuid4().hex}"
    conv_id2 = f"conv-list-b-{uuid4().hex}"
    try:
        # Create checkpoints for different users
        cp1 = ConversationCheckpoint(
            metadata=ConversationMetadata(
                conversation_id=conv_id1,
                user_id="user-a",
                updated_at=datetime.now(timezone.utc),
            ),
            messages=[ChatMessage(role=MessageRole.USER, content="test")],
        )
        cp2 = ConversationCheckpoint(
            metadata=ConversationMetadata(
                conversation_id=conv_id2,
                user_id="user-b",
                updated_at=datetime.now(timezone.utc),
            ),
            messages=[ChatMessage(role=MessageRole.USER, content="test")],
        )

        try:
            await store.save_checkpoint(cp1)
            await store.save_checkpoint(cp2)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"Couchbase not reachable on localhost ({exc})")

        # List for user-a only
        results = await store.list_checkpoints(user_id="user-a", limit=10)
        user_a_convs = [r for r in results if r.get("conversation_id") == conv_id1]
        assert len(user_a_convs) == 1

        # Cleanup
        await store.delete_checkpoint(conv_id1)
        await store.delete_checkpoint(conv_id2)
    finally:
        await store.close()


async def test_couchbase_store_user_ownership_verification():
    """
    Verify that load_checkpoint returns None when user_id doesn't match.
    """
    store = _make_store()
    conv_id = f"conv-owner-{uuid4().hex}"
    try:
        checkpoint = ConversationCheckpoint(
            metadata=ConversationMetadata(
                conversation_id=conv_id,
                user_id="owner-user",
            ),
            messages=[],
        )

        try:
            await store.save_checkpoint(checkpoint)
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"Couchbase not reachable on localhost ({exc})")

        # Load with correct user
        loaded = await store.load_checkpoint(conv_id, user_id="owner-user")
        assert loaded is not None

        # Load with wrong user
        loaded_wrong = await store.load_checkpoint(conv_id, user_id="other-user")
        assert loaded_wrong is None

        # Cleanup
        await store.delete_checkpoint(conv_id)
    finally:
        await store.close()
