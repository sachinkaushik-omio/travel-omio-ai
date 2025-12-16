# Frontend Documentation

## Overview

This directory contains technical documentation for the Travel with Omio AI frontend application.

## Documentation Index

### Core Features

#### [Conversation Management](./conversation-management.md)
Complete guide to conversation persistence, URL-based navigation, and stream isolation.

**Topics covered:**
- Anonymous user ID generation and persistence
- URL query parameter `c` for active conversation
- Sidebar conversation list and actions
- Stream isolation (abort + token guard)
- Cross-conversation leak prevention
- State management and API integration

**Use this when:** Understanding how conversations are created, persisted, loaded, and isolated from each other.

---

#### [Search Cards](./search-cards.md)
Detailed documentation on the persistent ticket result cards that appear in the chat timeline.

**Topics covered:**
- Data model (MessageEntry, TicketCard)
- Lifecycle and state management
- Rendering and anchoring
- Persistence across reloads
- Loading states

**Use this when:** Understanding how search results are displayed, stored, and maintained in the conversation.

---

#### [Sorting and Filtering](./sorting-and-filtering.md)
Comprehensive guide to the ticket sorting and filtering system.

**Topics covered:**
- Data flow pipeline
- All 6 sort options (Recommended, Cheapest, Fastest, etc.)
- All 5 filter types (Price, Duration, Changes, Time, Carrier)
- Helper functions and time parsing
- UI components and state management
- Performance considerations
- Edge cases and testing scenarios

**Use this when:** Understanding the full sorting and filtering implementation, architecture decisions, or debugging issues.

**Quick references:**
- [Sorting Reference](./sorting-reference.md) - Quick lookup for sort options and algorithms
- [Filtering Reference](./filtering-reference.md) - Quick lookup for filter types and logic

---

#### [Booked Tickets](./booked-tickets.md)
Documentation for the booked tickets panel and ticket management system.

**Topics covered:**
- Booked tickets panel UI
- Ticket fetching and display
- State management

**Use this when:** Working with the user's booking history and ticket management features.

---

### UI and Rendering

#### [Markdown Rendering](./markdown-rendering.md)
Guide to markdown support in chat messages.

**Topics covered:**
- Markdown component configuration
- Custom styling for chat bubbles
- Supported markdown features

**Use this when:** Modifying assistant message formatting or adding new markdown features.

---

#### [Notifications](./notifications.md)
Documentation for the notification system (if applicable).

**Use this when:** Implementing or debugging user notifications and alerts.

---

## Quick Reference Guides

### [Sorting Reference](./sorting-reference.md)

**Fast lookup for:**
- Sort option descriptions
- Algorithm implementations
- Edge case handling
- Performance characteristics

**Best for:** Developers who need a quick reminder of how each sort option works.

### [Filtering Reference](./filtering-reference.md)

**Fast lookup for:**
- Filter type descriptions
- UI components
- Helper function implementations
- Testing scenarios

**Best for:** Developers who need a quick reminder of how filters work and interact.

---

## Common Tasks

### Adding a New Sort Option

1. Add new option to `SortOption` type in `InlineTicketResults.tsx`
2. Add case to sort switch statement
3. Add option to dropdown UI
4. Document algorithm in [Sorting Reference](./sorting-reference.md)
5. Add test cases

### Adding a New Filter

1. Add new field to `FilterState` type in `InlineTicketResults.tsx`
2. Add filter logic to `filteredTickets` useMemo
3. Add UI control to filter panel
4. Update `activeFilterCount` calculation
5. Update `clearFilters` function
6. Document filter in [Filtering Reference](./filtering-reference.md)
7. Add test cases

### Modifying Search Card Display

1. Review [Search Cards](./search-cards.md) architecture
2. Identify component to modify:
   - `InlineTicketResults` - Container and filtering/sorting
   - `InlineTicketCard` - Individual ticket display
   - `MessageList` - Card anchoring and rendering
3. Make changes
4. Test card lifecycle (creation, updates, persistence)

### Debugging Filter Issues

1. Check [Filtering Reference](./filtering-reference.md) for expected behavior
2. Verify filter state in React DevTools
3. Check `filteredTickets` useMemo dependencies
4. Test with edge cases (missing data, unparseable values)
5. Verify active filter count calculation

### Debugging Sort Issues

1. Check [Sorting Reference](./sorting-reference.md) for expected algorithm
2. Log `sortedTickets` array before and after sort
3. Check for missing data fields (duration_minutes, stops, etc.)
4. Verify sort comparison function logic
5. Test with duplicate values to check stable sorting

---

## File Locations

| Feature | Component | Path |
|---------|-----------|------|
| Search Results Container | `InlineTicketResults` | `components/chat/InlineTicketResults.tsx` |
| Individual Ticket Card | `InlineTicketCard` | `components/chat/InlineTicketCard.tsx` |
| Message List | `MessageList` | `components/chat/MessageList.tsx` |
| Chat Window | `ChatWindow` | `components/chat/ChatWindow.tsx` |
| Booked Tickets Panel | `BookedTicketsPanel` | `components/BookedTicketsPanel.tsx` |
| Type Definitions | Various | `lib/state.ts` |
| API Client | Various | `lib/api.ts` |

---

## Architecture Diagrams

### Search Card Data Flow

```
User Message
    ↓
Backend (tool_start event)
    ↓
Create Loading Card ← Anchored to user message
    ↓
Backend (ticket_results event)
    ↓
Update Card with Tickets
    ↓
InlineTicketResults Component
    ↓
[Mode Filter] → [User Filters] → [Sort] → [Paginate]
    ↓
Display InlineTicketCards
```

### Sort & Filter Pipeline

```
Raw Tickets (from backend)
    ↓
Group by Travel Mode
    ↓
Select Active Mode (train/bus/flight/all)
    ↓
Apply User Filters
  - Price range
  - Max duration
  - Max changes
  - Time of day
  - Carriers
    ↓
Sort by Selected Option
  - Recommended (default)
  - Cheapest
  - Fastest
  - Earliest/Latest
  - Fewest Changes
    ↓
Paginate (5 per page)
    ↓
Render to UI
```

---

## Contributing

When adding new features or modifying existing ones:

1. **Update relevant documentation** in this directory
2. **Add examples** for complex logic
3. **Document edge cases** and how they're handled
4. **Update this README** if adding new docs
5. **Keep quick references in sync** with comprehensive guides

---

## Related Documentation

- **Backend Docs:** `../backend/docs/` - API routes, tools, and date resolution
- **Main README:** `../../README.md` - Project overview and setup instructions

