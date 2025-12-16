# Testing Guide: Conversation Management

## Overview

This guide provides manual and automated testing procedures for the conversation management features, including user scoping, URL navigation, and stream isolation.

## Backend Tests

### Running Backend Tests

```bash
cd backend
pytest tests/test_conversation_management.py -v
```

### Test Coverage

The backend test suite (`tests/test_conversation_management.py`) covers:

#### Basic Functionality
- ✅ List empty conversations
- ✅ List conversations with sorting by `updated_at`
- ✅ Rename conversation success and not found cases
- ✅ Delete conversation success and not found cases

#### User Scoping
- ✅ List conversations filtered by `user_id`
- ✅ List all conversations when `user_id` not provided
- ✅ Get history with ownership check (returns empty for wrong user)
- ✅ Rename with ownership check (fails for wrong user)
- ✅ Delete with ownership check (fails for wrong user)
- ✅ Stream endpoint validates user_id consistency (403 if mismatch)
- ✅ Stream creates new conversation with correct user_id
- ✅ Stream continues conversation with same user_id

### Running All Backend Tests

```bash
cd backend
pytest -v                    # All tests
pytest -k "conversation"     # Only conversation tests
pytest --cov=app            # With coverage report
```

## Frontend Manual Testing

### Prerequisites

1. Start the backend:
```bash
cd backend
docker-compose up  # or uvicorn app.main:app
```

2. Start the frontend:
```bash
cd frontend
npm run dev -- --port 3030
```

3. Open browser to `http://localhost:3030`

### Test Cases

#### TC-1: User ID Generation and Persistence

**Steps:**
1. Open browser developer tools (Console tab)
2. Check localStorage: `localStorage.getItem('omio_user_id')`
3. Expected: A user ID in format `user_{timestamp}_{random}`
4. Refresh page
5. Check localStorage again
6. Expected: Same user ID persists

**Verify:**
- [ ] User ID is generated on first load
- [ ] User ID persists across page refreshes
- [ ] User ID format is correct

---

#### TC-2: New Conversation Creation

**Steps:**
1. On home page (`/`), type a message
2. Press Enter to send
3. Wait for response

**Verify:**
- [ ] URL updates to `/?c={conversation_id}`
- [ ] Conversation ID is a valid UUID
- [ ] Message appears in chat
- [ ] Assistant response streams in

---

#### TC-3: Conversation Persistence Across Refresh

**Steps:**
1. Create a conversation (TC-2)
2. Note the conversation ID from URL
3. Refresh the page (F5 or Cmd+R)

**Verify:**
- [ ] URL still contains `?c={conversation_id}`
- [ ] Conversation history loads
- [ ] All previous messages are displayed
- [ ] Can continue the conversation

---

#### TC-4: Sidebar Conversation List

**Steps:**
1. Create 3 different conversations
2. Click hamburger menu to expand sidebar
3. Observe conversation list

**Verify:**
- [ ] All 3 conversations appear in sidebar
- [ ] Most recent conversation is at top
- [ ] Each shows correct title (first message excerpt)
- [ ] Active conversation is highlighted
- [ ] Loading state appears briefly while fetching

---

#### TC-5: Conversation Navigation

**Steps:**
1. Create 2 conversations (A and B)
2. Currently viewing B
3. Click conversation A in sidebar

**Verify:**
- [ ] URL updates to `/?c={conversation_A_id}`
- [ ] Chat window clears
- [ ] Conversation A history loads
- [ ] Messages from conversation A display
- [ ] No messages from conversation B visible

---

#### TC-6: Rename Conversation

**Steps:**
1. Create a conversation
2. Hover over conversation in sidebar
3. Click rename button (pencil icon)
4. Enter new title "Test Conversation"
5. Press OK

**Verify:**
- [ ] Prompt dialog appears
- [ ] Title updates in sidebar immediately
- [ ] Refresh page - new title persists
- [ ] Backend reflects change (check `/chat/conversations` API)

---

#### TC-7: Delete Conversation

**Steps:**
1. Create a conversation
2. Hover over conversation in sidebar
3. Click delete button (trash icon)
4. Confirm deletion

**Verify:**
- [ ] Confirmation dialog appears
- [ ] Conversation disappears from sidebar
- [ ] If deleting active conversation, UI returns to home (`/`)
- [ ] Conversation cannot be loaded by URL anymore
- [ ] Backend confirms deletion (404 on `/chat/history/{id}`)

---

#### TC-8: New Chat Button

**Steps:**
1. In an active conversation
2. Click "New Chat" button in sidebar

**Verify:**
- [ ] URL changes to `/` (no `?c` param)
- [ ] Chat window clears
- [ ] Welcome screen appears
- [ ] Previous conversation still in sidebar
- [ ] Can send new message to create new conversation

---

#### TC-9: Stream Isolation - Rapid Navigation

**Steps:**
1. Create conversation A
2. Send a message, wait for streaming to start
3. **Immediately** click "New Chat" before streaming finishes

**Verify:**
- [ ] Streaming stops immediately
- [ ] No stale messages from A appear in new chat
- [ ] No errors in browser console
- [ ] Can safely start new conversation
- [ ] Conversation A is still intact (load it from sidebar)

---

#### TC-10: Stream Isolation - Conversation Switch

**Steps:**
1. Create two conversations: A and B
2. In conversation A, send a message
3. **While A is still streaming**, click conversation B in sidebar

**Verify:**
- [ ] Streaming in A stops immediately
- [ ] Conversation B loads cleanly
- [ ] No messages from A leak into B
- [ ] No errors in browser console
- [ ] Both conversations remain intact

---

#### TC-11: User Scoping - Incognito Test

**Steps:**
1. In normal browser, create 2 conversations
2. Note the conversation IDs from URLs
3. Open incognito/private window
4. Navigate to `/?c={conversation_id_from_normal}`

**Verify:**
- [ ] Conversation does not load (different user ID)
- [ ] Empty message list or error message
- [ ] Sidebar shows no conversations
- [ ] Cannot access conversations from different user

---

#### TC-12: URL Sharing (Same User)

**Steps:**
1. Create a conversation
2. Copy URL with `?c=...`
3. Open URL in new tab (same browser, not incognito)

**Verify:**
- [ ] Conversation loads correctly
- [ ] All messages visible
- [ ] Can continue conversation
- [ ] Works because same user_id in localStorage

---

#### TC-13: Multiple Rapid Messages

**Steps:**
1. Start a conversation
2. Type and send 3 messages rapidly (without waiting for responses)

**Verify:**
- [ ] All 3 user messages appear immediately
- [ ] Responses stream in order
- [ ] No cross-talk between responses
- [ ] URL remains stable with one conversation ID
- [ ] All messages saved correctly

---

#### TC-14: Browser Back/Forward Navigation

**Steps:**
1. Create conversation A
2. Create conversation B
3. Create conversation C
4. Click browser back button twice

**Verify:**
- [ ] Back once → Conversation B loads
- [ ] Back again → Conversation A loads
- [ ] Forward button → Returns to B, then C
- [ ] Each conversation loads correctly
- [ ] No stale data from other conversations

---

#### TC-15: Long Conversation Persistence

**Steps:**
1. Create a conversation with 20+ messages
2. Close browser completely
3. Reopen browser
4. Navigate to the conversation URL

**Verify:**
- [ ] All 20+ messages load correctly
- [ ] Conversation metadata intact
- [ ] Can continue conversation
- [ ] Scrolling works smoothly

---

## API Integration Tests

### Using curl

Test user scoping with direct API calls:

```bash
# Set user IDs
USER1="user-test-123"
USER2="user-test-456"

# 1. Create conversation for user 1
curl -X POST http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d "{\"user_id\": \"$USER1\", \"role\": \"user\", \"content\": \"Test message\"}"
# Note the conversation_id from response

# 2. List conversations for user 1
CONV_ID="<conversation_id_from_step_1>"
curl "http://localhost:8000/chat/conversations?user_id=$USER1"
# Should return 1 conversation

# 3. Try to access with user 2
curl "http://localhost:8000/chat/history/$CONV_ID?user_id=$USER2"
# Should return empty messages (ownership check)

# 4. Try to delete with user 2
curl -X DELETE "http://localhost:8000/chat/conversations/$CONV_ID?user_id=$USER2"
# Should return 404

# 5. Delete with user 1
curl -X DELETE "http://localhost:8000/chat/conversations/$CONV_ID?user_id=$USER1"
# Should succeed
```

### Using Browser DevTools

**Test localStorage:**
```javascript
// Check user ID
console.log(localStorage.getItem('omio_user_id'));

// Clear and regenerate
localStorage.removeItem('omio_user_id');
location.reload();

// Verify new ID was generated
console.log(localStorage.getItem('omio_user_id'));
```

**Test API calls:**
```javascript
// List conversations
fetch('http://localhost:8000/chat/conversations?user_id=' + localStorage.getItem('omio_user_id'))
  .then(r => r.json())
  .then(d => console.log('Conversations:', d.conversations));

// Get specific history
fetch('http://localhost:8000/chat/history/YOUR_CONV_ID?user_id=' + localStorage.getItem('omio_user_id'))
  .then(r => r.json())
  .then(d => console.log('History:', d));
```

## Performance Testing

### Load Testing

Test with many conversations:

```python
# test_load_conversations.py
import asyncio
import httpx

async def create_conversations(n=100):
    async with httpx.AsyncClient() as client:
        for i in range(n):
            await client.post(
                'http://localhost:8000/chat/stream',
                json={
                    'user_id': f'load-test-user',
                    'role': 'user',
                    'content': f'Test message {i}'
                }
            )
    print(f'Created {n} conversations')

asyncio.run(create_conversations())
```

Then test frontend:
1. Expand sidebar
2. Verify conversations load quickly
3. Check no UI lag

### Memory Leak Testing

1. Open browser DevTools → Performance tab
2. Start recording
3. Perform 20 rapid conversation switches
4. Take heap snapshot
5. Verify no significant memory growth

## Automated E2E Tests (Future)

When setting up Playwright/Cypress:

```typescript
// e2e/conversation-management.spec.ts
describe('Conversation Management', () => {
  test('should create and persist conversation', async ({ page }) => {
    await page.goto('/');
    await page.fill('textarea', 'Hello');
    await page.press('textarea', 'Enter');
    
    // Wait for URL to update
    await page.waitForURL(/\?c=.+/);
    const url = page.url();
    expect(url).toContain('?c=');
    
    // Refresh and verify persistence
    await page.reload();
    expect(page.url()).toEqual(url);
  });
  
  test('should isolate streams', async ({ page }) => {
    // Create two conversations
    // Switch while streaming
    // Verify no cross-contamination
  });
  
  // ... more tests
});
```

## Regression Testing Checklist

Before each release, verify:

- [ ] All backend tests pass (`pytest`)
- [ ] All manual test cases pass
- [ ] No console errors in browser
- [ ] No linter errors
- [ ] User ID persists correctly
- [ ] URL navigation works
- [ ] Conversations scope per-user
- [ ] Stream isolation prevents leaks
- [ ] Rename/delete work correctly
- [ ] Performance acceptable (sidebar loads <500ms)

## Common Issues and Solutions

### Issue: Conversation doesn't load on page refresh

**Cause:** User ID mismatch or conversation deleted

**Debug:**
```javascript
// Check if user ID matches
const userId = localStorage.getItem('omio_user_id');
const convId = new URLSearchParams(location.search).get('c');
fetch(`http://localhost:8000/chat/history/${convId}?user_id=${userId}`)
  .then(r => r.json())
  .then(console.log);
```

### Issue: Stale messages appear in wrong conversation

**Cause:** Stream isolation bug

**Debug:**
- Check browser console for errors
- Verify streamTokenRef is incrementing
- Verify AbortController is being called

### Issue: Sidebar shows wrong conversations

**Cause:** User ID not passed to API

**Debug:**
```javascript
// Check API call
const response = await fetch('/chat/conversations?user_id=' + userId);
console.log(await response.json());
```

## Related Documentation

- [Backend Conversation Management](../../backend/docs/conversation-management.md)
- [Frontend Conversation Management](./conversation-management.md)
- [Backend Test Suite](../../backend/tests/test_conversation_management.py)

---

**Last Updated**: December 2025


