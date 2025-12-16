# Ticket Sorting and Filtering

## Overview

The ticket results display includes powerful sorting and filtering capabilities that allow users to refine search results within each travel mode (train/bus/flight). All sorting and filtering logic is self-contained within the `InlineTicketResults` component and operates on the currently selected travel mode tab.

## Architecture

### Data Flow Pipeline

The component applies transformations in this specific order:

```
Raw Tickets
    ↓
[1] Mode Filter (train/bus/flight/all)
    ↓
[2] User Filters (price, duration, stops, time, carrier)
    ↓
[3] Sort (recommended, cheapest, fastest, etc.)
    ↓
[4] Pagination (5 items per page)
    ↓
Display
```

This ensures:
- Filters always apply to the current mode's tickets only
- Sorting operates on the filtered subset
- Pagination resets to page 1 when any filter/sort/mode changes
- Empty states can distinguish between "no tickets in mode" vs "filters too strict"

### State Management

```typescript
// Sort state
const [sortOption, setSortOption] = useState<SortOption>("recommended");

// Filter panel visibility
const [showFilters, setShowFilters] = useState(false);

// Filter values
const [filters, setFilters] = useState<FilterState>({
  priceMin: null,
  priceMax: null,
  maxDuration: null,      // in minutes
  maxChanges: null,       // null = any
  timesOfDay: [],         // ["night", "morning", "afternoon", "evening"]
  carriers: [],           // ["Deutsche Bahn", "FlixBus", ...]
});
```

All state is local to `InlineTicketResults` - no global state or prop drilling required.

## Sorting Options

### 1. Recommended (Default)

**Algorithm:** Multi-criteria cascading sort

```typescript
sorted.sort((a, b) => {
  if (a.price !== b.price) return a.price - b.price;
  const aDur = a.duration_minutes ?? Infinity;
  const bDur = b.duration_minutes ?? Infinity;
  if (aDur !== bDur) return aDur - bDur;
  const aStops = a.stops ?? 0;
  const bStops = b.stops ?? 0;
  return aStops - bStops;
});
```

**Priority:**
1. **Cheapest price** (primary)
2. **Shortest duration** (secondary tie-breaker)
3. **Fewest changes** (tertiary tie-breaker)

**Example:**
```
Input tickets:
  A: €50, 3h, 1 change
  B: €50, 2h, 0 changes
  C: €45, 4h, 2 changes
  D: €50, 2h, 1 change

Output order: C, B, D, A
  - C wins (cheapest at €45)
  - B beats D (same price & duration, but 0 changes < 1)
  - A is last (slowest among €50 tickets)
```

**Why this matters:** Provides the best overall value by balancing cost, speed, and convenience.

### 2. Cheapest

**Algorithm:** Simple price ascending sort

```typescript
sorted.sort((a, b) => a.price - b.price);
```

**Use case:** Budget-conscious travelers who prioritize price above all else.

### 3. Fastest

**Algorithm:** Duration ascending sort, with missing durations last

```typescript
sorted.sort((a, b) => {
  const aDur = a.duration_minutes ?? Infinity;
  const bDur = b.duration_minutes ?? Infinity;
  return aDur - bDur;
});
```

**Edge case:** Tickets without `duration_minutes` are treated as `Infinity` and appear at the end.

**Use case:** Time-sensitive travelers who need the quickest route.

### 4. Earliest Departure

**Algorithm:** Parse departure times to minutes since midnight, sort ascending

```typescript
sorted.sort((a, b) => {
  const aTime = parseDepartureTime(a.departure_time) ?? Infinity;
  const bTime = parseDepartureTime(b.departure_time) ?? Infinity;
  return aTime - bTime;
});
```

**Time parsing:** Handles both ISO timestamps (`2024-01-15T14:30:00`) and simple time strings (`14:30`). Unparseable times go to the end.

**Use case:** Users who want to leave as early as possible.

### 5. Latest Departure

**Algorithm:** Same as Earliest Departure but descending

```typescript
sorted.sort((a, b) => {
  const aTime = parseDepartureTime(a.departure_time) ?? -Infinity;
  const bTime = parseDepartureTime(b.departure_time) ?? -Infinity;
  return bTime - aTime;
});
```

**Use case:** Users who want to maximize time at origin before leaving.

### 6. Fewest Changes

**Algorithm:** Sort by number of stops/changes ascending

```typescript
sorted.sort((a, b) => {
  const aStops = a.stops ?? 0;
  const bStops = b.stops ?? 0;
  return aStops - bStops;
});
```

**Edge case:** Missing `stops` data is treated as `0` (direct route).

**Use case:** Travelers who prefer simple, direct routes without transfers.

## Filtering Options

### 1. Price Range

**UI:** Two number input fields (min and max)

**Placeholders:** Dynamic based on actual price range in current mode
```typescript
placeholder={`Min (${priceRange.min})`}
placeholder={`Max (${priceRange.max})`}
```

**Logic:**
```typescript
if (filters.priceMin !== null && ticket.price < filters.priceMin) return false;
if (filters.priceMax !== null && ticket.price > filters.priceMax) return false;
```

**Behavior:**
- Both bounds are optional (can set only min, only max, or both)
- `null` values mean "no limit"
- Accepts decimal values (e.g., 49.99)

### 2. Max Duration

**UI:** Preset chips (≤2h, ≤4h, ≤6h, Any)

**Values:** `[120, 240, 360, null]` (minutes)

**Logic:**
```typescript
if (filters.maxDuration !== null) {
  if (!ticket.duration_minutes || ticket.duration_minutes > filters.maxDuration) {
    return false;
  }
}
```

**Behavior:**
- Tickets without duration data are excluded when any max is set
- "Any" (null) shows all tickets regardless of duration

**Use case:** Filter out long journeys (e.g., overnight trains).

### 3. Changes (Stops)

**UI:** Preset chips (Direct, Up to 1, Any)

**Values:** `[0, 1, null]`

**Logic:**
```typescript
if (filters.maxChanges !== null) {
  const stops = ticket.stops ?? 0;
  if (stops > filters.maxChanges) return false;
}
```

**Edge case:** Missing `stops` is treated as `0` (direct route).

**Use case:**
- "Direct" = non-stop routes only
- "Up to 1" = direct or one transfer
- "Any" = no restriction

### 4. Departure Time (Time of Day)

**UI:** Multi-select chips with emoji labels

**Options:**
- 🌙 Night (00:00-06:00)
- 🌅 Morning (06:00-12:00)
- ☀️ Afternoon (12:00-18:00)
- 🌆 Evening (18:00-24:00)

**Logic:**
```typescript
if (filters.timesOfDay.length > 0) {
  const depTime = parseDepartureTime(ticket.departure_time); // minutes since midnight
  if (depTime === null) return false;
  const timeOfDay = getTimeOfDay(depTime); // "night" | "morning" | "afternoon" | "evening"
  if (!timeOfDay || !filters.timesOfDay.includes(timeOfDay)) return false;
}
```

**Time categorization:**
```typescript
function getTimeOfDay(minutes: number): TimeOfDay | null {
  if (minutes >= 0 && minutes < 360) return "night";     // 00:00-06:00
  if (minutes >= 360 && minutes < 720) return "morning"; // 06:00-12:00
  if (minutes >= 720 && minutes < 1080) return "afternoon"; // 12:00-18:00
  if (minutes >= 1080 && minutes < 1440) return "evening"; // 18:00-24:00
  return null;
}
```

**Behavior:**
- Multiple time slots can be selected simultaneously
- Empty array means "any time"
- Tickets with unparseable departure times are excluded

**Use case:** Avoid red-eye flights, find morning trains, etc.

### 5. Carriers

**UI:** Multi-select buttons, dynamically populated from available tickets

**Logic:**
```typescript
// Extract unique carriers from current mode's tickets
const availableCarriers = getUniqueCarriers(modeFilteredTickets);

// Filter
if (filters.carriers.length > 0) {
  if (!ticket.carrier || !filters.carriers.includes(ticket.carrier)) {
    return false;
  }
}
```

**Behavior:**
- Only shows carriers that exist in the current mode's results
- Carrier list updates when switching modes
- Empty array means "all carriers"
- Scrollable if many carriers are present (`max-h-32 overflow-y-auto`)

**Use case:** Prefer specific airlines/rail operators or avoid certain carriers.

## Helper Functions

### Time Parsing

```typescript
function parseDepartureTime(timeStr?: string): number | null {
  if (!timeStr) return null;
  
  // Try ISO format first (e.g., "2024-01-15T14:30:00")
  const isoMatch = timeStr.match(/T(\d{2}):(\d{2})/);
  if (isoMatch) {
    return parseInt(isoMatch[1], 10) * 60 + parseInt(isoMatch[2], 10);
  }
  
  // Try HH:MM format
  const timeMatch = timeStr.match(/^(\d{1,2}):(\d{2})/);
  if (timeMatch) {
    return parseInt(timeMatch[1], 10) * 60 + parseInt(timeMatch[2], 10);
  }
  
  return null;
}
```

**Returns:** Minutes since midnight (0-1439) or `null` if unparseable.

**Examples:**
- `"2024-01-15T14:30:00"` → `870` (14 × 60 + 30)
- `"14:30"` → `870`
- `"9:05"` → `545`
- `"invalid"` → `null`

### Carrier Extraction

```typescript
function getUniqueCarriers(tickets: TicketOption[]): string[] {
  const carriers = new Set<string>();
  tickets.forEach((ticket) => {
    if (ticket.carrier) {
      carriers.add(ticket.carrier);
    }
  });
  return Array.from(carriers).sort();
}
```

**Returns:** Alphabetically sorted array of unique carrier names.

## UI Components

### Sort Dropdown

**Location:** Below travel mode tabs, left side of toolbar

```tsx
<select
  value={sortOption}
  onChange={(e) => setSortOption(e.target.value as SortOption)}
  className="bg-surface-lighter text-slate-200 text-sm rounded-lg..."
>
  <option value="recommended">Recommended</option>
  <option value="cheapest">Cheapest</option>
  <option value="fastest">Fastest</option>
  <option value="earliest">Earliest Departure</option>
  <option value="latest">Latest Departure</option>
  <option value="fewest-changes">Fewest Changes</option>
</select>
```

### Filter Button

**Location:** Below travel mode tabs, right of sort dropdown

**Features:**
- Filter icon (funnel SVG)
- Active filter count badge (only shown when > 0)
- Toggles filter panel visibility

```tsx
<button onClick={() => setShowFilters(!showFilters)}>
  <svg>...</svg>
  Filters
  {activeFilterCount > 0 && (
    <span className="badge">{activeFilterCount}</span>
  )}
</button>
```

**Active filter counting:**
```typescript
const activeFilterCount = useMemo(() => {
  let count = 0;
  if (filters.priceMin !== null || filters.priceMax !== null) count++;
  if (filters.maxDuration !== null) count++;
  if (filters.maxChanges !== null) count++;
  if (filters.timesOfDay.length > 0) count++;
  if (filters.carriers.length > 0) count++;
  return count;
}, [filters]);
```

### Filter Panel

**Visibility:** Controlled by `showFilters` state

**Layout:** Collapsible panel below toolbar, contains all filter controls in a vertical stack with consistent spacing

**Features:**
- Dynamic price range placeholders
- Preset chips for duration and changes
- Multi-select emoji time chips
- Scrollable carrier list (if many carriers)
- "Clear All Filters" button (only shown when filters active)

### Results Count

**Location:** Right side of toolbar

```tsx
<span className="ml-auto text-xs text-slate-500">
  {sortedTickets.length} result{sortedTickets.length !== 1 ? "s" : ""}
</span>
```

**Updates:** Reflects the count after all filters and sorting are applied.

## Empty States

### No Results in Mode

**Condition:** `modeFilteredTickets.length === 0`

**Display:**
```
No results available for this travel mode.
```

**Cause:** Backend returned no tickets for the selected mode (e.g., no flights on this route).

### No Results After Filtering

**Condition:** `modeFilteredTickets.length > 0 && sortedTickets.length === 0 && activeFilterCount > 0`

**Display:**
```
[Filter icon]
No matches found
Try adjusting your filters
[Clear All Filters button]
```

**Cause:** User's filters are too restrictive and eliminated all tickets.

**Action:** Clear All Filters button resets filter state and shows all mode results again.

## User Experience Features

### 1. Auto-Reset Pagination

```typescript
useEffect(() => {
  setCurrentPage(1);
}, [activeMode, sortOption, filters]);
```

**Why:** When sort or filters change, the user should see results from page 1 (not be stuck on an empty page 5).

### 2. Mode-Scoped Filters

Carrier list and price range dynamically update based on selected mode:

```typescript
const { priceRange, availableCarriers } = useMemo(() => {
  if (modeFilteredTickets.length === 0) {
    return { priceRange: { min: 0, max: 1000 }, availableCarriers: [] };
  }
  const prices = modeFilteredTickets.map((t) => t.price);
  return {
    priceRange: { min: Math.min(...prices), max: Math.max(...prices) },
    availableCarriers: getUniqueCarriers(modeFilteredTickets),
  };
}, [modeFilteredTickets]);
```

**Why:** Filters should reflect the actual data in the current mode. If trains cost €20-€100 but buses cost €5-€30, switching modes should update the price range guidance.

### 3. Filter Persistence

Filters persist when switching modes, but the carrier list updates to show only relevant carriers for the new mode.

**Why:** If a user sets "Direct only" for trains, that preference likely applies to buses too. But "Deutsche Bahn" won't appear in the bus carrier list.

### 4. Active Filter Badge

Visual feedback showing how many filter categories are active (1-5).

**Why:** Helps users understand why result count is low and provides affordance to open filter panel.

## Performance Considerations

### Memoization Strategy

All expensive computations are memoized with correct dependencies:

```typescript
// Mode grouping and stats (depends on raw tickets)
const { groupedTickets, modeStats } = useMemo(() => {...}, [tickets]);

// Mode filtering (depends on mode selection)
const modeFilteredTickets = useMemo(() => {...}, [activeMode, tickets, groupedTickets]);

// Price range calculation (depends on mode-filtered tickets)
const { priceRange, availableCarriers } = useMemo(() => {...}, [modeFilteredTickets]);

// User filters (depends on filter state)
const filteredTickets = useMemo(() => {...}, [modeFilteredTickets, filters]);

// Sorting (depends on filtered tickets and sort option)
const sortedTickets = useMemo(() => {...}, [filteredTickets, sortOption]);

// Active filter count (depends on filter state)
const activeFilterCount = useMemo(() => {...}, [filters]);
```

**Why:** Prevents unnecessary re-computation on every render. For example, re-sorting 100 tickets on every keystroke in the price input would be wasteful.

### Time Complexity

| Operation | Complexity | Notes |
|-----------|------------|-------|
| Mode filtering | O(n) | Single pass through tickets |
| Price/duration/stops filtering | O(n) | Single pass through mode-filtered tickets |
| Time of day filtering | O(n) | With regex parsing per ticket |
| Carrier filtering | O(n) | Simple string comparison |
| Sorting | O(n log n) | JavaScript's Timsort |
| Pagination | O(1) | Array slice by index |

**Total:** O(n log n) dominated by sorting step.

**Real-world:** For typical result sets (10-100 tickets), all operations complete in <5ms on modern devices.

## Edge Cases

### Missing or Invalid Data

| Field | Handling |
|-------|----------|
| `ticket.duration_minutes` missing | Treated as `Infinity` in sorting, excluded by duration filter |
| `ticket.stops` missing | Treated as `0` (direct route) |
| `ticket.departure_time` unparseable | `null`, excluded by time-of-day filter |
| `ticket.carrier` missing | Excluded by carrier filter, not shown in carrier list |
| `ticket.price` invalid | Should never happen (required field), fallback to `0` |

### Empty Filter States

- `null` values in filter state mean "no restriction"
- Empty arrays (`timesOfDay: []`, `carriers: []`) mean "any"
- Only when a filter has a non-null/non-empty value does it actually restrict results

### Mode Switching

When switching modes:
1. Filter values persist (user intent preserved)
2. Carrier list updates (shows only carriers in new mode)
3. Price range placeholders update (reflects new mode's range)
4. Page resets to 1
5. Previously selected carriers may not exist in new mode → effectively ignored

## Testing Scenarios

### Sort Testing

1. **Recommended:** Verify three-level cascade (price → duration → stops)
2. **Cheapest:** Tickets strictly in price order
3. **Fastest:** Tickets in duration order, missing durations last
4. **Earliest/Latest:** Time parsing works for ISO and HH:MM formats
5. **Fewest Changes:** Direct routes appear first

### Filter Testing

1. **Price:** Min only, max only, both, exact match, no match
2. **Duration:** Each preset (2h, 4h, 6h), exclude missing durations
3. **Changes:** Direct only (0), up to 1, any
4. **Time of Day:** Each slot, multiple slots, edge times (05:59 vs 06:00)
5. **Carrier:** Single carrier, multiple carriers, carrier not in mode

### Interaction Testing

1. Apply filter → result count decreases
2. Clear filter → result count increases
3. Switch mode → carrier list updates, filters persist
4. Change sort → order changes but count stays same
5. Apply filter that eliminates all results → empty state with clear button
6. Sort + filter combination → both applied correctly

## Implementation File

**Location:** `frontend/components/chat/InlineTicketResults.tsx`

**Lines of code:** ~715 (including all sort/filter logic, helpers, and UI)

**Dependencies:**
- React hooks: `useState`, `useMemo`, `useEffect`
- Type imports from `@/lib/state`
- Child component: `InlineTicketCard`

**No external dependencies:** All sorting and filtering logic is vanilla JavaScript with no libraries required.

