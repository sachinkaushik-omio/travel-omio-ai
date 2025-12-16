# Search Cards: Display and Maintenance

## Overview

Search cards (ticket result cards) are persistent UI artifacts that display travel options in the chat timeline. Each card is anchored to the user message that triggered the search, allowing multiple search results to coexist in the conversation. This creates a durable search history where users can compare different routes and options side-by-side.

## Architecture

### Data Model

#### MessageEntry (`lib/state.ts`)

```typescript
type MessageEntry = {
  id: string;           // Stable UI-only ID (e.g., "msg-1234567890-abc123")
  message: ChatMessage; // The actual chat message (role, content, etc.)
};
```

Chat messages are wrapped in entries with stable IDs to enable anchoring and efficient React rendering.

#### TicketCard (`lib/state.ts`)

```typescript
type TicketCard = {
  id: string;                    // Unique card ID
  anchorMessageId: string;       // ID of the user message that triggered this search
  tickets: TicketOption[];       // Normalized ticket results
  routeInfo?: RouteInfo;         // Search parameters (origin, destination, dates, passengers)
  status: "loading" | "ready";   // Loading state during API call, ready when complete
};
```

Each card is independent and contains all data needed to render its results.

## Lifecycle

### 1. User Submits Search Query

When a user sends a message:

```typescript
const userMessageId = `msg-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
const userEntry: MessageEntry = { id: userMessageId, message: userMessage };

setMessageEntries((prev) => [...prev, userEntry]);
latestUserMessageIdRef.current = userMessageId; // Track for anchoring
```

**Key**: The `latestUserMessageIdRef` stores which message will anchor the upcoming search results.

### 2. Search Tool Starts (`tool_start` event)

When the backend begins searching for tickets:

```typescript
if (event.tool_name === "discover_tickets" && latestUserMessageIdRef.current) {
  const cardId = `card-${Date.now()}`;
  setTicketCards((prev) => [
    ...prev,  // IMPORTANT: Don't clear existing cards
    {
      id: cardId,
      anchorMessageId: latestUserMessageIdRef.current!,
      tickets: [],
      status: "loading",
    },
  ]);
}
```

**Key**: New cards are **appended**, not replaced. This preserves previous search results.

### 3. Results Arrive (`ticket_results` event)

When the backend returns ticket options:

```typescript
const normalizedTickets = normalizeTicketOptions(event.results);

// Fetch updated slots for routeInfo
fetchHistory(event.conversation_id).then((history) => {
  const routeInfo = slotsToRouteInfo(history.slots);
  
  setTicketCards((prev) => {
    const next = [...prev];
    // Update the most recent loading card
    for (let i = next.length - 1; i >= 0; i--) {
      if (next[i].status === "loading") {
        next[i] = {
          ...next[i],
          tickets: normalizedTickets,
          routeInfo,
          status: "ready",
        };
        break;
      }
    }
    return next;
  });
});
```

**Key**: Only the most recent loading card is updated, leaving all other cards intact.

## Rendering

### MessageList Component

The `MessageList` component renders cards alongside their anchor messages:

```typescript
export function MessageList({ messageEntries, ticketCards }: Props) {
  return (
    <div className="flex flex-col gap-4">
      {messageEntries.map((entry) => {
        // Find all cards anchored to this message
        const cardsForThisMessage = ticketCards.filter(
          card => card.anchorMessageId === entry.id
        );
        
        return (
          <div key={entry.id}>
            <MessageBubble message={entry.message} />
            
            {/* Render all anchored cards */}
            {cardsForThisMessage.map((card) => (
              <InlineTicketResults 
                key={card.id}
                tickets={card.tickets} 
                routeInfo={card.routeInfo}
                isLoading={card.status === "loading"}
              />
            ))}
          </div>
        );
      })}
    </div>
  );
}
```

**Key Benefits**:
- Cards render **directly after** their anchor message
- Multiple cards can anchor to the same message (rare but supported)
- Card order is determined by message order in the timeline
- React keys are stable (`entry.id`, `card.id`) for efficient updates

## Persistence Across Reloads

When opening a saved conversation (`openConversation` in `ChatWindow.tsx`):

### 1. Load History and Convert Messages

```typescript
const history = await fetchHistory(id);

// Create entries with deterministic IDs
const entries: MessageEntry[] = history.messages.map((msg, idx) => ({
  id: `${id}-msg-${idx}`,
  message: msg,
}));
setMessageEntries(entries);
```

### 2. Rebuild Cards from Tool Messages

```typescript
const rebuiltCards: TicketCard[] = [];
const routeInfo = slotsToRouteInfo(history.slots);

for (let i = 0; i < entries.length; i++) {
  const entry = entries[i];
  
  // Check if this is a discover_tickets tool result
  if (entry.message.role === "tool" && entry.message.toolName === "discover_tickets") {
    try {
      const toolContent = JSON.parse(entry.message.content);
      
      if (toolContent.results && Array.isArray(toolContent.results)) {
        // Find the preceding user message as anchor
        let anchorId = entry.id;
        for (let j = i - 1; j >= 0; j--) {
          if (entries[j].message.role === "user") {
            anchorId = entries[j].id;
            break;
          }
        }
        
        rebuiltCards.push({
          id: `card-${entry.id}`,
          anchorMessageId: anchorId,
          tickets: normalizeTicketOptions(toolContent.results),
          routeInfo,
          status: "ready",
        });
      }
    } catch (parseErr) {
      // Skip unparseable tool messages
    }
  }
}

setTicketCards(rebuiltCards);
```

**Key**: Tool messages stored by the backend contain the JSON `results` array, allowing full reconstruction of ticket cards.

## Loading States

### Loading Card Display

When `status === "loading"`:
- `InlineTicketResults` component shows a spinner with "Searching for the best routes..." message
- Empty `tickets` array (no results rendered yet)
- No route info displayed

### Ready Card Display

When `status === "ready"`:
- Full ticket list with filtering tabs (trains, buses, flights)
- Route header with origin → destination
- Pagination if more than 5 results
- Each ticket card is clickable to open booking link

## State Management Summary

| State | Type | Purpose |
|-------|------|---------|
| `messageEntries` | `MessageEntry[]` | All chat messages with stable IDs |
| `ticketCards` | `TicketCard[]` | All search result cards (current + historical) |
| `latestUserMessageIdRef` | `React.RefObject<string \| null>` | Tracks which message will anchor the next card |

## Key Files

| File | Responsibility |
|------|----------------|
| `frontend/lib/state.ts` | Type definitions for `MessageEntry` and `TicketCard` |
| `frontend/components/chat/ChatWindow.tsx` | State management, SSE event handling, card lifecycle |
| `frontend/components/chat/MessageList.tsx` | Renders messages and anchored cards |
| `frontend/components/chat/InlineTicketResults.tsx` | Displays individual ticket card UI |
| `backend/app/routes/chat.py` | Emits `tool_start`, `tool_end`, `ticket_results` SSE events |

## Example Flow

```
User: "Show me trains from Berlin to Paris tomorrow"
  ↓
[User message created with ID: msg-1234-abc]
  ↓
[latestUserMessageIdRef = msg-1234-abc]
  ↓
[tool_start event received]
  ↓
[Loading card created, anchored to msg-1234-abc]
  ↓
[UI shows spinner below user message]
  ↓
[ticket_results event received with 15 tickets]
  ↓
[Loading card updated to ready with tickets + routeInfo]
  ↓
[UI shows ticket tabs and results]
  ↓
User: "What about buses?"
  ↓
[New user message ID: msg-5678-def]
  ↓
[latestUserMessageIdRef = msg-5678-def]
  ↓
[New loading card created, anchored to msg-5678-def]
  ↓
[Previous card (msg-1234-abc) remains visible above]
  ↓
[Both result cards now visible in timeline]
```

## Design Decisions

### UI-Only State

Ticket cards are maintained as frontend state and reconstructed from tool messages on reload. The backend stores tool messages with full `results` JSON, which serves as the source of truth. This approach:
- Avoids duplicating large data structures in the database
- Keeps backend checkpoint schema focused on conversation state
- Allows frontend to evolve card rendering without backend migration

### Anchor by Message ID

Each card stores an `anchorMessageId` linking it to a specific user message. This provides:
- Stable references even if messages are inserted/removed
- Support for filtering/hiding messages without breaking card placement
- Clear semantic relationship between searches and their triggers
- Foundation for future features like collapsible message groups

### Multiple Cards per Message

The rendering logic supports multiple cards anchored to the same message via `ticketCards.filter(card => card.anchorMessageId === entry.id)`. This design:
- Handles edge cases like retry logic or duplicate searches
- Supports future multi-tool scenarios where one query triggers multiple searches
- Adds minimal complexity (Array.filter is fast for typical counts of ~5-10 cards)
- Provides flexibility for complex conversation flows

## Future Enhancements

### Collapsible Cards

Add a collapsed state to `TicketCard`:

```typescript
type TicketCard = {
  // ... existing fields
  collapsed: boolean;
};
```

Users could minimize old search results to reduce scroll distance.

### Card Refresh

Add a "Refresh" button to re-run the search with current dates:

```typescript
const handleRefreshCard = (cardId: string) => {
  // Extract search params from routeInfo
  // Trigger new search with updated dates
  // Create new card with same anchor
};
```

### Search Comparison

Allow users to compare multiple search results side-by-side:

```typescript
const [compareMode, setCompareMode] = useState(false);
const [selectedCards, setSelectedCards] = useState<string[]>([]);
```

### Export Results

Add export functionality to save cards as PDF/CSV:

```typescript
const exportCard = (card: TicketCard) => {
  // Generate PDF with tickets table
  // Or CSV for spreadsheet import
};
```

## Troubleshooting

### Cards Not Appearing

**Symptom**: New search doesn't show results.

**Check**:
1. Is `latestUserMessageIdRef.current` set correctly?
2. Is `tool_start` event with `discover_tickets` being received?
3. Is the loading card being created in `ticketCards` state?
4. Is `ticket_results` event arriving with non-empty `results`?

**Debug**:
```typescript
console.log('User message ID:', latestUserMessageIdRef.current);
console.log('Ticket cards:', ticketCards);
```

### Cards Appearing in Wrong Location

**Symptom**: Card renders below wrong message.

**Check**:
1. Is the `anchorMessageId` correct in the card?
2. Does a message entry exist with that ID?
3. Is the filter in `MessageList` matching correctly?

**Debug**:
```typescript
console.log('Card anchor:', card.anchorMessageId);
console.log('Entry IDs:', messageEntries.map(e => e.id));
```

### Cards Not Persisting After Reload

**Symptom**: Opening conversation shows messages but no cards.

**Check**:
1. Are tool messages present in `history.messages`?
2. Does tool message `content` contain valid JSON with `results`?
3. Is `toolName` field set to `"discover_tickets"`?
4. Is the rebuild loop in `openConversation` executing?

**Debug**:
```typescript
console.log('Rebuilt cards:', rebuiltCards);
console.log('Tool messages:', entries.filter(e => e.message.role === 'tool'));
```

## Testing Checklist

- [ ] First search creates a card
- [ ] Second search creates a new card (first remains visible)
- [ ] Third search creates another card (both previous remain)
- [ ] Cards show loading state during search
- [ ] Cards update to ready state when results arrive
- [ ] Cards display correct route info (origin, destination, date)
- [ ] Reloading conversation restores all cards
- [ ] Cards appear below correct user messages
- [ ] Empty results show "No results" message
- [ ] New conversation starts with no cards

