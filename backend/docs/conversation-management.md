# Conversation Management

## Overview

The backend provides a complete conversation management system that allows users to:
- Create and continue multi-turn conversations
- List their conversation history
- Load specific conversations
- Rename conversations
- Delete conversations

All conversations are scoped per-user using `user_id` to ensure data privacy and isolation.

## Data Model

### ConversationCheckpoint

Each conversation is stored as a `ConversationCheckpoint` document in Couchbase:

```python
class ConversationCheckpoint(BaseModel):
    metadata: ConversationMetadata
    slots: SlotState
    messages: List[ChatMessage]
    pending_tool_calls: List[ToolCall]
    tool_results: List[ToolResult]
```

### ConversationMetadata

```python
class ConversationMetadata(BaseModel):
    conversation_id: str              # Unique conversation identifier (UUID)
    user_id: Optional[str]            # User identifier for ownership
    locale: Optional[str]             # User locale (e.g., "en-US")
    currency: Optional[str]           # Preferred currency (e.g., "EUR")
    timezone: Optional[str]           # IANA timezone (e.g., "Europe/Berlin")
    channel: str = "web"              # Communication channel
    title: Optional[str]              # User-visible conversation title
    created_at: Optional[datetime]    # Timestamp when conversation was created
    updated_at: Optional[datetime]    # Timestamp of last update
```

### SlotState

Tracks extracted information about the user's travel plans:

```python
class SlotState(BaseModel):
    origin: Optional[str]             # Origin location name
    destination: Optional[str]        # Destination location name
    origin_id: Optional[str]          # Origin position ID
    destination_id: Optional[str]     # Destination position ID
    departure_date: Optional[date]    # Departure date
    return_date: Optional[date]       # Return date (for round trips)
    adults: int = 1                   # Number of adult passengers
    children: int = 0                 # Number of child passengers
    infants: int = 0                  # Number of infant passengers
    travel_class: Optional[str]       # Travel class preference
```

## API Endpoints

### 1. Stream Chat Turn

Start or continue a conversation with streaming responses.

**Endpoint:** `POST /chat/stream`

**Request Body:**
```json
{
  "conversation_id": "optional-uuid",  // Omit to create new conversation
  "user_id": "user-123",               // Required for user scoping
  "role": "user",
  "content": "I want to go to Paris tomorrow",
  "timezone": "America/Los_Angeles"    // Optional, auto-detected by frontend
}
```

**Response:** Server-Sent Events (SSE) stream

**Event Types:**
- `assistant_delta`: Streaming text chunks
- `assistant_message`: Final complete message
- `tool_start`: Tool execution started
- `tool_end`: Tool execution completed
- `ticket_results`: Ticket search results
- `stream_end`: Stream completed
- `error`: Error occurred

**Example Event:**
```json
{
  "type": "assistant_delta",
  "conversation_id": "abc-123",
  "delta": "I can help you find tickets to Paris."
}
```

**Behavior:**
- If `conversation_id` is provided, loads existing conversation and appends new turn
- If `conversation_id` is omitted, generates new UUID and creates new conversation
- Verifies `user_id` consistency: once a conversation is created with a `user_id`, all subsequent turns must use the same `user_id`
- Returns 403 if attempting to continue conversation owned by different user

### 2. List Conversations

Get a list of conversations for a specific user.

**Endpoint:** `GET /chat/conversations`

**Query Parameters:**
- `user_id` (optional): Filter conversations by user (recommended for multi-user systems)
- `limit` (optional): Maximum number of results (default: 50)

**Example Request:**
```
GET /chat/conversations?user_id=user-123&limit=20
```

**Response:**
```json
{
  "conversations": [
    {
      "conversation_id": "abc-123",
      "title": "Trip to Paris planning",
      "created_at": "2025-12-15T10:30:00Z",
      "updated_at": "2025-12-15T11:45:00Z",
      "message_count": 8,
      "user_id": "user-123"
    },
    ...
  ]
}
```

**Notes:**
- Results are sorted by `updated_at` descending (most recent first)
- If `user_id` is not provided, returns all conversations (use with caution in multi-user systems)

### 3. Get Conversation History

Load the complete history of a specific conversation.

**Endpoint:** `GET /chat/history/{conversation_id}`

**Query Parameters:**
- `user_id` (optional): Verify ownership before returning data

**Example Request:**
```
GET /chat/history/abc-123?user_id=user-123
```

**Response:**
```json
{
  "conversation_id": "abc-123",
  "metadata": {
    "conversation_id": "abc-123",
    "user_id": "user-123",
    "title": "Trip to Paris planning",
    "timezone": "Europe/Berlin",
    "created_at": "2025-12-15T10:30:00Z",
    "updated_at": "2025-12-15T11:45:00Z"
  },
  "slots": {
    "origin": "Berlin",
    "destination": "Paris",
    "origin_id": "123",
    "destination_id": "456",
    "departure_date": "2025-12-16",
    "adults": 2
  },
  "messages": [
    {
      "role": "user",
      "content": "I want to go to Paris tomorrow"
    },
    {
      "role": "assistant",
      "content": "I can help you find tickets from Berlin to Paris..."
    }
  ]
}
```

**Behavior:**
- If `user_id` is provided and doesn't match conversation owner, returns empty response
- If conversation not found, returns empty messages array

### 4. Rename Conversation

Update the title of a conversation.

**Endpoint:** `PATCH /chat/conversations/{conversation_id}`

**Query Parameters:**
- `user_id` (optional): Verify ownership before updating

**Request Body:**
```json
{
  "title": "Weekend trip to Paris"
}
```

**Response:**
```json
{
  "conversation_id": "abc-123",
  "title": "Weekend trip to Paris"
}
```

**Status Codes:**
- `200 OK`: Successfully updated
- `404 Not Found`: Conversation not found or not owned by user

### 5. Delete Conversation

Permanently delete a conversation and all its history.

**Endpoint:** `DELETE /chat/conversations/{conversation_id}`

**Query Parameters:**
- `user_id` (optional): Verify ownership before deleting

**Example Request:**
```
DELETE /chat/conversations/abc-123?user_id=user-123
```

**Response:**
```json
{
  "deleted": true,
  "conversation_id": "abc-123"
}
```

**Status Codes:**
- `200 OK`: Successfully deleted
- `404 Not Found`: Conversation not found or not owned by user

## Storage Layer

### Couchbase Store

All conversations are persisted in Couchbase using the `CouchbaseStore` class.

**Location:** `backend/app/storage/couchbase.py`

**Key Methods:**

```python
# Save or update a conversation
await store.save_checkpoint(checkpoint: ConversationCheckpoint)

# Load a conversation (with optional user ownership check)
checkpoint = await store.load_checkpoint(
    conversation_id: str,
    user_id: Optional[str] = None
)

# List conversations (with optional user filtering)
conversations = await store.list_checkpoints(
    user_id: Optional[str] = None,
    limit: int = 50
)

# Update conversation metadata (with optional user ownership check)
success = await store.update_checkpoint_metadata(
    conversation_id: str,
    user_id: Optional[str] = None,
    title: Optional[str] = None
)

# Delete a conversation (with optional user ownership check)
success = await store.delete_checkpoint(
    conversation_id: str,
    user_id: Optional[str] = None
)
```

### Document Structure in Couchbase

Each conversation is stored as a single document with the conversation ID as the document key:

```json
{
  "metadata": {
    "conversation_id": "abc-123",
    "user_id": "user-123",
    "title": "Trip to Paris",
    ...
  },
  "slots": {
    "origin": "Berlin",
    ...
  },
  "messages": [
    {...}
  ],
  "pending_tool_calls": [],
  "tool_results": []
}
```

## User Scoping & Ownership

### Why User Scoping?

User scoping ensures:
- **Privacy**: Users only see their own conversations
- **Security**: Users cannot access or modify others' conversations
- **Multi-tenancy**: System can safely serve multiple users

### How It Works

1. **User ID Generation**: Frontend generates a stable anonymous user ID and stores it in `localStorage`
2. **Request Tagging**: All API requests include the `user_id` parameter
3. **Ownership Verification**: Backend verifies ownership before returning or modifying data
4. **Filtering**: List operations only return conversations owned by the requesting user

### Implementation Strategy

**For new conversations:**
- Frontend includes `user_id` in stream request
- Backend creates conversation with that `user_id` in metadata

**For continuing conversations:**
- Backend verifies that provided `user_id` matches stored `metadata.user_id`
- Returns 403 if mismatch detected

**For list/history/rename/delete:**
- Backend filters/checks ownership using `user_id` query parameter
- Returns 404 if conversation not found or not owned by user

## Error Handling

### Common HTTP Status Codes

- `200 OK`: Request successful
- `400 Bad Request`: Invalid request format or missing required fields
- `403 Forbidden`: User attempting to access conversation owned by different user
- `404 Not Found`: Conversation not found or not owned by user
- `500 Internal Server Error`: Server-side error (database, LLM, etc.)

### Error Response Format

```json
{
  "detail": "Conversation not found or access denied"
}
```

## Best Practices

### 1. Always Include user_id

Include `user_id` in all conversation-related requests to ensure proper scoping:

```python
# Good
conversations = await store.list_checkpoints(user_id="user-123")

# Avoid (returns all conversations)
conversations = await store.list_checkpoints()
```

### 2. Derive Conversation Title from First Message

The system automatically derives a title from the first user message:

```python
title = _derive_title(payload.content, max_length=50)
```

Users can rename conversations later using the PATCH endpoint.

### 3. Filter Tool Messages from UI

Tool messages (role="tool") are internal and should not be displayed in the UI. Filter them when loading history:

```python
user_facing_messages = [
    msg for msg in checkpoint.messages
    if msg.role != MessageRole.TOOL
]
```

### 4. Handle Missing Conversations Gracefully

If a conversation is not found, return an empty response rather than an error:

```python
if not checkpoint:
    return {"conversation_id": conversation_id, "messages": [], "slots": None}
```

## Testing

### Unit Tests

Test conversation management in isolation:

```python
# Test list with user filtering
conversations = await store.list_checkpoints(user_id="user-123")
assert all(c["user_id"] == "user-123" for c in conversations)

# Test ownership verification
checkpoint = await store.load_checkpoint("abc-123", user_id="user-456")
assert checkpoint is None  # Different user, should return None
```

### Integration Tests

Test full conversation lifecycle:

1. Create new conversation via stream
2. Verify conversation appears in list
3. Load conversation history
4. Rename conversation
5. Delete conversation
6. Verify conversation no longer appears in list

## Related Documentation

- [Chat Routes](../app/routes/chat.py): Full implementation
- [Couchbase Store](../app/storage/couchbase.py): Storage layer
- [State Schemas](../app/graph/state.py): Data models
- [Frontend Conversation Management](../../frontend/docs/conversation-management.md): Client-side behavior

---

**Last Updated**: December 2025

