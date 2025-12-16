# Test Cases: Conversation Management

## Summary

This document provides a comprehensive test suite for the conversation management feature, covering backend API endpoints, frontend UI, and integration scenarios.

## Backend Tests

### Location
`backend/tests/test_conversation_management.py`

### Running Tests

```bash
cd backend

# Run all conversation management tests
pytest tests/test_conversation_management.py -v

# Run specific test
pytest tests/test_conversation_management.py::test_list_conversations_filtered_by_user_id -v

# Run with coverage
pytest tests/test_conversation_management.py --cov=app.routes.chat --cov=app.storage.couchbase
```

### Test Coverage

#### 1. Basic Conversation Operations

| Test | Description | Status |
|------|-------------|--------|
| `test_list_conversations_empty` | List returns empty array when no conversations exist | ✅ |
| `test_list_conversations_returns_summaries_sorted_and_limited` | Conversations sorted by updated_at desc, respects limit | ✅ |
| `test_rename_conversation_success` | Can successfully rename a conversation | ✅ |
| `test_rename_conversation_not_found` | Returns 404 when renaming non-existent conversation | ✅ |
| `test_delete_conversation_success` | Can successfully delete a conversation | ✅ |
| `test_delete_conversation_not_found` | Returns 404 when deleting non-existent conversation | ✅ |

#### 2. User Scoping & Ownership

| Test | Description | Status |
|------|-------------|--------|
| `test_list_conversations_filtered_by_user_id` | List only returns conversations for specified user_id | ✅ |
| `test_list_conversations_without_user_id_returns_all` | List returns all conversations when user_id omitted | ✅ |
| `test_get_history_with_ownership_check` | History returns empty for wrong user_id | ✅ |
| `test_rename_conversation_with_ownership_check` | Rename fails (404) for wrong user_id | ✅ |
| `test_delete_conversation_with_ownership_check` | Delete fails (404) for wrong user_id | ✅ |
| `test_stream_user_id_consistency_validation` | Stream returns 403 when continuing conversation with different user_id | ✅ |
| `test_stream_creates_new_conversation_with_user_id` | New conversation created with provided user_id | ✅ |
| `test_stream_continues_conversation_with_same_user_id` | Can continue conversation with matching user_id | ✅ |

## Frontend Manual Test Cases

### Prerequisites

1. Start backend: `docker-compose up` or `uvicorn app.main:app`
2. Start frontend: `npm run dev -- --port 3030`
3. Open `http://localhost:3030` in browser

### Test Suite

#### TC-1: User ID Generation

**Objective:** Verify stable anonymous user ID is created and persisted

**Steps:**
1. Open browser DevTools → Console
2. Run: `localStorage.getItem('omio_user_id')`
3. Refresh page
4. Check again

**Expected:**
- User ID format: `user_{timestamp}_{random}`
- Same ID persists across refreshes
- New ID generated after clearing localStorage

**Pass Criteria:** ✅ User ID stable and persistent

---

#### TC-2: New Conversation via Home Page

**Objective:** Creating new conversation updates URL and persists

**Steps:**
1. Navigate to `/` (home page)
2. Type "Hello" in input
3. Press Enter

**Expected:**
- URL updates to `/?c={uuid}`
- Message appears in chat
- Assistant response streams in
- Conversation saved to backend

**Pass Criteria:** ✅ URL updated, conversation created

---

#### TC-3: Conversation Persistence

**Objective:** Conversation loads from URL on page refresh

**Steps:**
1. Create conversation (TC-2)
2. Note conversation ID from URL
3. Refresh page (F5)

**Expected:**
- URL parameter `c` retained
- Full conversation history loads
- Can continue conversation

**Pass Criteria:** ✅ History persists across refresh

---

#### TC-4: Sidebar Conversation List

**Objective:** Sidebar shows user's conversations

**Steps:**
1. Create 3 different conversations
2. Click hamburger menu to expand sidebar

**Expected:**
- All 3 conversations listed
- Sorted by most recent first
- Correct titles displayed
- Active conversation highlighted

**Pass Criteria:** ✅ All conversations visible and sorted

---

#### TC-5: Switch Between Conversations

**Objective:** Clicking sidebar loads correct conversation

**Steps:**
1. Create conversations A and B
2. Currently viewing B
3. Click A in sidebar

**Expected:**
- URL changes to `/?c={A_id}`
- A's messages load
- No messages from B visible

**Pass Criteria:** ✅ Correct conversation loads

---

#### TC-6: Rename Conversation

**Objective:** Users can rename conversations

**Steps:**
1. Create conversation
2. Hover over it in sidebar
3. Click pencil icon
4. Enter "My Trip"
5. Confirm

**Expected:**
- Title updates in sidebar
- Persists after refresh
- Backend updated

**Pass Criteria:** ✅ Title updated and persisted

---

#### TC-7: Delete Conversation

**Objective:** Users can delete conversations

**Steps:**
1. Create conversation
2. Hover in sidebar
3. Click trash icon
4. Confirm

**Expected:**
- Removed from sidebar
- If active, returns to home
- Cannot load via URL anymore

**Pass Criteria:** ✅ Conversation deleted

---

#### TC-8: New Chat Button

**Objective:** New Chat clears state and creates fresh conversation

**Steps:**
1. In active conversation
2. Click "New Chat" button

**Expected:**
- URL changes to `/`
- Chat clears
- Welcome screen appears
- Old conversation still in sidebar

**Pass Criteria:** ✅ Clean slate for new conversation

---

#### TC-9: Stream Isolation - New Chat

**Objective:** No data leaks when starting new chat during streaming

**Steps:**
1. Create conversation A
2. Send message
3. **Immediately** click "New Chat" before response finishes

**Expected:**
- Streaming stops
- No messages from A appear in new chat
- No console errors
- A remains intact in sidebar

**Pass Criteria:** ✅ No cross-conversation leaks

---

#### TC-10: Stream Isolation - Conversation Switch

**Objective:** No data leaks when switching conversations during streaming

**Steps:**
1. Create conversations A and B
2. In A, send message
3. **While streaming**, click B in sidebar

**Expected:**
- A's stream stops
- B loads cleanly
- No messages from A in B
- Both conversations intact

**Pass Criteria:** ✅ Streams properly isolated

---

#### TC-11: User Scoping - Incognito

**Objective:** Conversations scoped per-user

**Steps:**
1. Normal browser: create conversation
2. Copy URL with `?c=...`
3. Open incognito window
4. Paste URL

**Expected:**
- Conversation doesn't load (different user)
- Empty message list
- Sidebar empty in incognito

**Pass Criteria:** ✅ User isolation works

---

#### TC-12: Multiple Rapid Messages

**Objective:** System handles rapid input without mixing responses

**Steps:**
1. Send 3 messages quickly without waiting

**Expected:**
- All 3 user messages appear
- Responses arrive in order
- No cross-talk
- Single conversation ID

**Pass Criteria:** ✅ Messages processed correctly

---

#### TC-13: Browser Back/Forward

**Objective:** Browser navigation loads correct conversations

**Steps:**
1. Create A, B, C
2. Press back button twice

**Expected:**
- Back → B loads
- Back → A loads
- Forward → Returns to B, then C

**Pass Criteria:** ✅ History navigation works

---

## API Integration Tests

### Using curl

Test user scoping directly:

```bash
# Set users
USER1="test-user-1"
USER2="test-user-2"
BASE="http://localhost:8000"

# 1. Create conversation for user 1
CONV=$(curl -s -X POST $BASE/chat/stream \
  -H "Content-Type: application/json" \
  -d "{\"user_id\": \"$USER1\", \"role\": \"user\", \"content\": \"Test\"}" \
  | grep -o '"conversation_id":"[^"]*"' | cut -d'"' -f4 | head -1)

echo "Created conversation: $CONV"

# 2. List for user 1 - should see conversation
curl "$BASE/chat/conversations?user_id=$USER1"

# 3. List for user 2 - should be empty
curl "$BASE/chat/conversations?user_id=$USER2"

# 4. Get history with user 2 - should be empty
curl "$BASE/chat/history/$CONV?user_id=$USER2"

# 5. Try to delete with user 2 - should fail
curl -X DELETE "$BASE/chat/conversations/$CONV?user_id=$USER2"

# 6. Delete with user 1 - should succeed
curl -X DELETE "$BASE/chat/conversations/$CONV?user_id=$USER1"
```

## Test Fixtures

### FakeStore (backend/tests/conftest.py)

Mock Couchbase store for testing:

```python
@pytest.fixture
def fake_store(monkeypatch):
    store = FakeStore()
    import app.routes.chat as chat_routes
    monkeypatch.setattr(chat_routes, "store", store, raising=True)
    return store
```

**Features:**
- In-memory checkpoint storage
- User ID filtering
- Ownership verification
- Matches production `CouchbaseStore` API

### FakeGraph (backend/tests/conftest.py)

Mock LangGraph for streaming tests:

```python
@pytest.fixture
def fake_graph(monkeypatch):
    graph = FakeGraph(delta="Hello", final="Hello world")
    import app.routes.chat as chat_routes
    monkeypatch.setattr(chat_routes, "graph", graph, raising=True)
    return graph
```

## Regression Test Checklist

Before each release:

- [ ] All backend tests pass: `pytest tests/test_conversation_management.py`
- [ ] All 13 manual frontend tests pass
- [ ] API integration tests pass
- [ ] No console errors in browser
- [ ] No linter errors
- [ ] User ID persists correctly
- [ ] URL navigation works
- [ ] Stream isolation confirmed
- [ ] Performance acceptable (<500ms sidebar load)

## Common Issues

### Issue: Tests fail with SSL/Permission error

**Cause:** System Python SSL certificate issue

**Solution:**
```bash
# Use project venv
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e .
pytest tests/test_conversation_management.py -v
```

### Issue: Frontend conversation doesn't load

**Debug:**
```javascript
// Check user ID
console.log(localStorage.getItem('omio_user_id'));

// Check API
const userId = localStorage.getItem('omio_user_id');
const convId = new URLSearchParams(location.search).get('c');
fetch(`/chat/history/${convId}?user_id=${userId}`)
  .then(r => r.json())
  .then(console.log);
```

### Issue: Stream events leak across conversations

**Debug:**
- Check browser console for errors
- Verify `streamTokenRef` increments on conversation switch
- Verify `AbortController.abort()` is called

## Documentation

- [Backend API Docs](backend/docs/conversation-management.md)
- [Frontend Implementation](frontend/docs/conversation-management.md)
- [Manual Testing Guide](frontend/docs/testing-conversation-management.md)
- [Test Code](backend/tests/test_conversation_management.py)

---

**Last Updated**: December 2025


