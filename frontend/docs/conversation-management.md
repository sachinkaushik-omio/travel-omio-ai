# Conversation Management (Frontend)

## Overview

The frontend provides a complete conversation management UI that allows users to:
- Start new conversations
- Continue existing conversations
- Navigate between conversations via URL
- View conversation history in a sidebar
- Rename and delete conversations
- Seamlessly switch between conversations without data leaks

## User Identity Management

### Anonymous User IDs

The system generates a stable anonymous user ID for each browser and stores it in `localStorage`.

**Implementation:** `lib/api.ts`

```typescript
const USER_ID_KEY = "omio_user_id";

export function ensureUserId(): string {
  let userId = localStorage.getItem(USER_ID_KEY);
  if (!userId) {
    // Generate a new anonymous user ID
    userId = `user_${Date.now()}_${Math.random().toString(36).substring(2, 11)}`;
    localStorage.setItem(USER_ID_KEY, userId);
  }
  return userId;
}
```

**Format:** `user_{timestamp}_{random}`

**Example:** `user_1734264000000_k3n8x2p9q`

### When User ID is Created

- On first page load (when `ensureUserId()` is first called)
- Persisted across page refreshes and browser sessions
- Tied to a specific browser/device
- Cleared if user clears localStorage

### Privacy Considerations

- User IDs are anonymous (not linked to email or personal info)
- Only used for conversation scoping
- Users can "reset" by clearing browser data
- No server-side user authentication required (can be added later)

## URL-Based Navigation

### Query Parameter: `c`

The active conversation is tracked via the URL query parameter `c`:

```
https://example.com/           → No active conversation (home)
https://example.com/?c=abc-123 → Conversation "abc-123" is active
```

### URL Sync Behavior

| Action | URL Update | State Update |
|--------|-----------|--------------|
| Page load with `?c=...` | No change | Load conversation from URL |
| User sends first message | Set `?c={new-id}` | Create new conversation |
| Click conversation in sidebar | Set `?c={id}` | Load conversation |
| Click "New Chat" button | Remove `?c` (→ `/`) | Clear conversation state |
| Delete active conversation | Remove `?c` (→ `/`) | Clear conversation state |

### Implementation

**File:** `components/chat/ChatWindow.tsx`

```typescript
const router = useRouter();
const searchParams = useSearchParams();

// Restore conversation from URL on mount
useEffect(() => {
  const conversationIdFromUrl = searchParams.get("c");
  if (conversationIdFromUrl && conversationIdFromUrl !== conversationId) {
    openConversation(conversationIdFromUrl);
  }
}, []);

// Update URL when conversation changes
const openConversation = async (id: string) => {
  // ... load history ...
  setConversationId(id);
  router.replace(`/?c=${id}`);
};

// Clear URL when starting new chat
const handleNewChat = () => {
  // ... clear state ...
  router.replace("/");
};
```

### Benefits of URL-Based State

✅ **Shareable Links**: Users can bookmark or share specific conversations  
✅ **Browser Navigation**: Back/forward buttons work as expected  
✅ **Page Refresh**: Conversation persists across page reloads  
✅ **Single Source of Truth**: URL is authoritative for which conversation is active  

## Stream Isolation

### The Problem: Cross-Conversation Data Leaks

Without proper isolation, events from a previous streaming request can arrive after the user has:
- Clicked "New Chat"
- Switched to a different conversation
- Deleted the current conversation

This causes stale messages to appear in the wrong conversation.

### Solution: Two-Layer Isolation

#### Layer 1: AbortController

Each streaming request creates its own `AbortController`:

```typescript
const abortControllerRef = useRef<AbortController | null>(null);

async function handleSend() {
  // Create new controller for this request
  abortControllerRef.current = new AbortController();
  
  await streamChatTurn(
    { ... },
    onEvent,
    abortControllerRef.current.signal  // Pass signal
  );
}

// Abort on conversation switch or new chat
const handleNewChat = () => {
  if (abortControllerRef.current) {
    abortControllerRef.current.abort();
    abortControllerRef.current = null;
  }
  // ... clear state ...
};
```

**What it does:**
- Cancels the network request
- Prevents new events from arriving
- Raises `AbortError` in the stream handler

**Limitation:**
- Events that were already received but not yet processed can still leak

#### Layer 2: Stream Token Guard

A monotonic counter tracks which stream is "current":

```typescript
const streamTokenRef = useRef<number>(0);

async function handleSend() {
  // Increment token to invalidate previous streams
  streamTokenRef.current += 1;
  const currentStreamToken = streamTokenRef.current;
  
  await streamChatTurn(
    { ... },
    (event) => {
      // Ignore events from stale streams
      if (currentStreamToken !== streamTokenRef.current) {
        return;
      }
      // Process event...
    },
    signal
  );
}
```

**What it does:**
- Each new stream gets a unique token
- Event handlers check if their token is still current
- Events from old streams are silently discarded

**When token is incremented:**
- Starting a new chat message (user clicks send)
- Opening a different conversation (sidebar click)
- Starting a new chat (New Chat button)

### Complete Isolation Flow

```
User sends message in Conversation A
  → streamTokenRef = 1
  → Start streaming...
  
User clicks "New Chat" (while A is still streaming)
  → Abort controller (cancels network)
  → streamTokenRef = 2 (invalidates token 1)
  → Clear UI state
  
Late event arrives from Conversation A stream
  → Event handler checks: token 1 ≠ current token 2
  → Event is discarded ✅ No leak!
```

## Conversation Sidebar

### Loading Conversations

Conversations are loaded when the sidebar is expanded:

```typescript
const refreshConversations = async () => {
  setConversationsLoading(true);
  try {
    const items = await fetchConversations(50, userId.current);
    setConversations(items);
  } finally {
    setConversationsLoading(false);
  }
};

useEffect(() => {
  if (!sidebarExpanded) return;
  refreshConversations();
}, [sidebarExpanded]);
```

### Displaying Conversations

Each conversation shows:
- **Title**: First message excerpt or user-provided name
- **Active indicator**: Highlighted if `conversation_id === current`
- **Actions**: Rename and delete buttons (visible on hover)

```tsx
{conversations.map((c) => {
  const isActive = c.conversation_id === conversationId;
  return (
    <div key={c.conversation_id} className={isActive ? "active" : ""}>
      <button onClick={() => openConversation(c.conversation_id)}>
        {c.title || "Untitled chat"}
      </button>
      {/* Rename and delete buttons */}
    </div>
  );
})}
```

### Conversation Actions

**Rename:**
```typescript
const newTitle = window.prompt("Rename chat", currentTitle);
if (newTitle) {
  await renameConversation(c.conversation_id, newTitle, userId.current);
  // Update local state to reflect change
}
```

**Delete:**
```typescript
if (window.confirm("Delete this chat?")) {
  await deleteConversation(c.conversation_id, userId.current);
  // Remove from sidebar
  // If deleting active conversation, trigger handleNewChat()
}
```

## API Integration

### All API Calls Include user_id

Every conversation-related API call includes the user ID for proper scoping:

```typescript
// Stream a new turn
await streamChatTurn({
  conversationId,
  userId: userId.current,  // ✅ Always included
  message: "..."
});

// Fetch conversation history
await fetchHistory(conversationId, userId.current);

// List conversations
await fetchConversations(limit, userId.current);

// Rename conversation
await renameConversation(conversationId, newTitle, userId.current);

// Delete conversation
await deleteConversation(conversationId, userId.current);
```

### Handling Ownership Errors

If a user tries to access a conversation they don't own, the backend returns 404:

```typescript
try {
  await fetchHistory(conversationId, userId.current);
} catch (err) {
  // Show error: "Conversation not found"
  // Or redirect to home page
}
```

## State Management

### Key State Variables

```typescript
// Core conversation state
const [conversationId, setConversationId] = useState<string | undefined>();
const [messages, setMessages] = useState<ChatMessage[]>([]);

// Sidebar state
const [conversations, setConversations] = useState<ConversationSummary[]>([]);
const [sidebarExpanded, setSidebarExpanded] = useState(false);

// Streaming state
const [isStreaming, setIsStreaming] = useState(false);
const abortControllerRef = useRef<AbortController | null>(null);
const streamTokenRef = useRef<number>(0);

// User identity
const userId = useRef<string>("");
```

### State Transitions

**Start New Conversation:**
```
conversationId: undefined → {new-uuid}
messages: [] → [user-message, assistant-message, ...]
URL: / → /?c={new-uuid}
```

**Load Existing Conversation:**
```
conversationId: undefined → {existing-uuid}
messages: [] → [loaded-messages...]
URL: / → /?c={existing-uuid}
```

**New Chat (Clear State):**
```
conversationId: {current} → undefined
messages: [...] → []
URL: /?c={current} → /
streamTokenRef: N → N+1
```

## Common Failure Modes & Solutions

### Problem: User refreshes page, conversation lost

**Solution:** ✅ URL query param `c` persists conversation across refreshes

### Problem: User clicks "New Chat" but old messages appear

**Solution:** ✅ Stream token guard discards stale events

### Problem: User switches conversations rapidly, messages appear in wrong chat

**Solution:** ✅ Stream token guard + abort controller prevent leaks

### Problem: Sidebar shows conversations from other users

**Solution:** ✅ All API calls filter by `user_id`

### Problem: URL shows `?c=...` but conversation doesn't load

**Cause:** Conversation deleted, or user_id mismatch

**Solution:** Check browser console for API errors, verify user_id is consistent

### Problem: "New Chat" button doesn't clear conversation

**Cause:** Missing abort logic or URL not cleared

**Solution:** Ensure `handleNewChat()` calls `router.replace("/")` and aborts streaming

## Testing Strategies

### Manual Testing Checklist

- [ ] Load page, start new conversation → URL updates to `?c=...`
- [ ] Refresh page → Conversation persists
- [ ] Send message while streaming → Previous stream aborts cleanly
- [ ] Click "New Chat" while streaming → No stale messages appear
- [ ] Open conversation from sidebar → URL updates, correct history loads
- [ ] Delete active conversation → Returns to home (`/`)
- [ ] Rename conversation → Title updates in sidebar
- [ ] Open developer tools, clear `localStorage` → New user ID generated
- [ ] Copy URL with `?c=...`, open in incognito → 404 or empty (different user)

### Automated Testing

**Test stream isolation:**
```typescript
test("stale stream events are ignored", async () => {
  const { handleSend, handleNewChat, streamTokenRef } = setup();
  
  // Start stream
  handleSend("message 1");
  const token1 = streamTokenRef.current;
  
  // Start new chat (increments token)
  handleNewChat();
  const token2 = streamTokenRef.current;
  
  expect(token2).toBeGreaterThan(token1);
  
  // Simulate late event from token1
  const staleEvent = { type: "assistant_delta", /* ... */ };
  // Event should be ignored
});
```

## Performance Considerations

### Lazy Load Conversations

Only fetch conversations when sidebar is expanded:

```typescript
useEffect(() => {
  if (!sidebarExpanded) return;  // Don't fetch if collapsed
  refreshConversations();
}, [sidebarExpanded]);
```

### Pagination for Large History

For users with hundreds of conversations, implement pagination:

```typescript
// Fetch conversations in batches
const fetchMore = async () => {
  const nextBatch = await fetchConversations(50, userId, offset);
  setConversations(prev => [...prev, ...nextBatch]);
};
```

### Debounce Rapid Switches

If users rapidly click between conversations, debounce the API calls:

```typescript
const debouncedOpenConversation = useMemo(
  () => debounce(openConversation, 300),
  []
);
```

## Related Documentation

- [Backend Conversation Management](../../backend/docs/conversation-management.md): API endpoints and data model
- [API Client](../lib/api.ts): Implementation of `streamChatTurn`, `fetchHistory`, etc.
- [Chat Window](../components/chat/ChatWindow.tsx): Main UI component

---

**Last Updated**: December 2025

