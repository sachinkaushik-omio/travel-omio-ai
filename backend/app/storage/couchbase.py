from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict, List, Optional

from couchbase.auth import PasswordAuthenticator
from couchbase.cluster import Cluster
from couchbase.options import ClusterOptions, QueryOptions
from couchbase.exceptions import DocumentNotFoundException, CouchbaseException
import couchbase.subdocument as SD

from app.config import Settings, get_settings
from app.graph.state import ConversationCheckpoint


class CouchbaseStore:
    """
    Couchbase storage backend for conversation checkpoints.

    Uses bucket/scope/collection hierarchy:
    - Bucket: travel_chat (configurable)
    - Scope: _default
    - Collection: checkpoints
    """

    def __init__(self, settings: Settings):
        self._connection_string = settings.couchbase_connection_string
        self._username = settings.couchbase_username
        self._password = settings.couchbase_password
        self._bucket_name = settings.couchbase_bucket
        # Community Edition uses _default scope and collection
        self._scope_name = "_default"
        self._collection_name = "_default"

        self._cluster: Optional[Cluster] = None
        self._bucket = None
        self._collection = None

    def _ensure_connection(self):
        """Lazily initialize the Couchbase connection."""
        if self._cluster is None:
            auth = PasswordAuthenticator(self._username, self._password)
            options = ClusterOptions(auth)

            self._cluster = Cluster.connect(self._connection_string, options)
            # Wait for cluster to be ready
            self._cluster.wait_until_ready(timedelta(seconds=10))

            self._bucket = self._cluster.bucket(self._bucket_name)
            scope = self._bucket.scope(self._scope_name)
            self._collection = scope.collection(self._collection_name)

    async def save_checkpoint(self, checkpoint: ConversationCheckpoint) -> None:
        """Upsert a checkpoint document."""
        self._ensure_connection()

        doc_id = checkpoint.metadata.conversation_id
        # Serialize with JSON mode for datetime handling
        data = checkpoint.model_dump(mode="json")

        self._collection.upsert(doc_id, data)

    async def load_checkpoint(
        self, conversation_id: str, user_id: Optional[str] = None
    ) -> Optional[ConversationCheckpoint]:
        """
        Load a conversation checkpoint by ID.

        Args:
            conversation_id: The conversation ID to load
            user_id: Optional user ID to verify ownership

        Returns:
            The checkpoint if found and owned by user (if user_id specified), None otherwise
        """
        self._ensure_connection()

        try:
            result = self._collection.get(conversation_id)
            data = result.content_as[dict]
            checkpoint = ConversationCheckpoint.model_validate(data)

            # Verify ownership if user_id specified
            if user_id and checkpoint.metadata.user_id != user_id:
                return None

            return checkpoint
        except DocumentNotFoundException:
            return None

    async def list_checkpoints(
        self, user_id: Optional[str] = None, limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        List conversation checkpoints using N1QL query.
        Returns list sorted by updated_at descending (newest first).

        Args:
            user_id: Optional user ID to filter conversations by owner
            limit: Maximum number of results to return
        """
        self._ensure_connection()

        # Build N1QL query with parameterized values
        keyspace = f"`{self._bucket_name}`.`{self._scope_name}`.`{self._collection_name}`"

        if user_id:
            query = f"""
                SELECT
                    metadata.conversation_id,
                    metadata.title,
                    metadata.created_at,
                    metadata.updated_at,
                    metadata.user_id,
                    ARRAY_LENGTH(messages) AS message_count
                FROM {keyspace}
                WHERE metadata.conversation_id IS NOT MISSING
                  AND metadata.user_id = $user_id
                ORDER BY metadata.updated_at DESC
                LIMIT $limit
            """
            options = QueryOptions(named_parameters={"user_id": user_id, "limit": limit})
        else:
            query = f"""
                SELECT
                    metadata.conversation_id,
                    metadata.title,
                    metadata.created_at,
                    metadata.updated_at,
                    metadata.user_id,
                    ARRAY_LENGTH(messages) AS message_count
                FROM {keyspace}
                WHERE metadata.conversation_id IS NOT MISSING
                ORDER BY metadata.updated_at DESC
                LIMIT $limit
            """
            options = QueryOptions(named_parameters={"limit": limit})

        result = self._cluster.query(query, options)

        results = []
        for row in result.rows():
            results.append(dict(row))

        return results

    async def update_checkpoint_metadata(
        self,
        conversation_id: str,
        user_id: Optional[str] = None,
        title: Optional[str] = None,
    ) -> bool:
        """
        Update only the metadata fields of a checkpoint.

        Args:
            conversation_id: The conversation ID to update
            user_id: Optional user ID to verify ownership
            title: New title for the conversation

        Returns:
            True if successful, False if not found or not owned by user
        """
        self._ensure_connection()

        try:
            # First verify the document exists and check ownership
            result = self._collection.get(conversation_id)
            data = result.content_as[dict]

            # Verify ownership if user_id specified
            if user_id:
                doc_user_id = data.get("metadata", {}).get("user_id")
                if doc_user_id != user_id:
                    return False

            # Update title if provided using subdocument operations
            if title is not None:
                self._collection.mutate_in(
                    conversation_id, [SD.upsert("metadata.title", title)]
                )

            return True
        except DocumentNotFoundException:
            return False

    async def delete_checkpoint(
        self, conversation_id: str, user_id: Optional[str] = None
    ) -> bool:
        """
        Delete a conversation checkpoint.

        Args:
            conversation_id: The conversation ID to delete
            user_id: Optional user ID to verify ownership

        Returns:
            True if deleted, False if not found or not owned by user
        """
        self._ensure_connection()

        try:
            # Verify ownership before deletion if user_id specified
            if user_id:
                result = self._collection.get(conversation_id)
                data = result.content_as[dict]
                doc_user_id = data.get("metadata", {}).get("user_id")
                if doc_user_id != user_id:
                    return False

            self._collection.remove(conversation_id)
            return True
        except DocumentNotFoundException:
            return False

    async def close(self) -> None:
        """Close the cluster connection."""
        if self._cluster:
            self._cluster.close()
            self._cluster = None
            self._bucket = None
            self._collection = None


def get_couchbase_store(settings: Optional[Settings] = None) -> CouchbaseStore:
    return CouchbaseStore(settings or get_settings())
