# Ticket Sorting - Quick Reference

## Overview

Sorting operates on filtered tickets within the currently selected travel mode tab. Users can choose from 6 sort options via a dropdown in the toolbar.

## Sort Options

### 1. Recommended (Default)

**Best for:** General users wanting good value

**Algorithm:** Three-level cascade
```
1. Lowest price (primary)
2. Shortest duration (if prices equal)
3. Fewest changes (if price + duration equal)
```

**Example:**
```
€45, 4h, 2 changes  ← Cheapest wins
€50, 2h, 0 changes  ← Same price tier, fastest + direct
€50, 2h, 1 change   ← Same price + duration, more changes
€50, 3h, 1 change   ← Most expensive + slowest
```

### 2. Cheapest

**Best for:** Budget travelers

**Algorithm:** Sort by price ascending
```typescript
sorted.sort((a, b) => a.price - b.price);
```

### 3. Fastest

**Best for:** Time-sensitive travel

**Algorithm:** Sort by duration ascending
```typescript
sorted.sort((a, b) => {
  const aDur = a.duration_minutes ?? Infinity;
  const bDur = b.duration_minutes ?? Infinity;
  return aDur - bDur;
});
```

**Note:** Tickets without duration go to end (treated as Infinity)

### 4. Earliest Departure

**Best for:** Morning departures, maximizing time at destination

**Algorithm:** Sort by departure time ascending
```typescript
// Parses "2024-01-15T14:30" or "14:30" → minutes since midnight
sorted.sort((a, b) => {
  const aTime = parseDepartureTime(a.departure_time) ?? Infinity;
  const bTime = parseDepartureTime(b.departure_time) ?? Infinity;
  return aTime - bTime;
});
```

### 5. Latest Departure

**Best for:** Maximizing time at origin

**Algorithm:** Sort by departure time descending
```typescript
sorted.sort((a, b) => {
  const aTime = parseDepartureTime(a.departure_time) ?? -Infinity;
  const bTime = parseDepartureTime(b.departure_time) ?? -Infinity;
  return bTime - aTime;
});
```

### 6. Fewest Changes

**Best for:** Travelers wanting simple, direct routes

**Algorithm:** Sort by stops/changes ascending
```typescript
sorted.sort((a, b) => {
  const aStops = a.stops ?? 0;
  const bStops = b.stops ?? 0;
  return aStops - bStops;
});
```

**Note:** Missing stops treated as 0 (direct route)

## UI Component

**Location:** Below travel mode tabs, left side of toolbar

```tsx
<select value={sortOption} onChange={(e) => setSortOption(e.target.value)}>
  <option value="recommended">Recommended</option>
  <option value="cheapest">Cheapest</option>
  <option value="fastest">Fastest</option>
  <option value="earliest">Earliest Departure</option>
  <option value="latest">Latest Departure</option>
  <option value="fewest-changes">Fewest Changes</option>
</select>
```

## Pipeline Position

```
Raw Tickets
    ↓
Mode Filter (train/bus/flight)
    ↓
User Filters (price, duration, etc.)
    ↓
→ SORT ← [You are here]
    ↓
Pagination
    ↓
Display
```

## State Management

```typescript
const [sortOption, setSortOption] = useState<SortOption>("recommended");

const sortedTickets = useMemo(() => {
  const sorted = [...filteredTickets];
  switch (sortOption) {
    case "recommended": /* ... */
    case "cheapest": /* ... */
    // etc.
  }
  return sorted;
}, [filteredTickets, sortOption]);
```

## Edge Cases

| Scenario | Behavior |
|----------|----------|
| Missing `duration_minutes` | Treated as `Infinity` (appears at end in duration-based sorts) |
| Missing `stops` | Treated as `0` (direct route) |
| Unparseable `departure_time` | Treated as `Infinity` or `-Infinity` (appears at end) |
| All tickets have same value | Original order preserved (stable sort) |

## Performance

- **Time complexity:** O(n log n) - JavaScript Timsort
- **Typical dataset:** 10-100 tickets
- **Typical time:** <5ms on modern devices

## Testing

```typescript
// Test recommended sort cascade
const tickets = [
  { price: 50, duration_minutes: 180, stops: 1 },
  { price: 50, duration_minutes: 120, stops: 0 },
  { price: 45, duration_minutes: 240, stops: 2 },
];

// After recommended sort:
// [45/240/2, 50/120/0, 50/180/1]
//  ↑ cheapest wins despite being slower
```

## Implementation

**File:** `frontend/components/chat/InlineTicketResults.tsx`

**Lines:** ~50 lines of sorting logic in `useMemo` hook

**Dependencies:** None (vanilla JavaScript)

