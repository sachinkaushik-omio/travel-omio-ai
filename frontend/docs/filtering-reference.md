# Ticket Filtering - Quick Reference

## Overview

Filters allow users to narrow down ticket results based on changes (stops), duration, departure time, arrival time, price, and carrier. All filters apply within the currently selected travel mode tab.

**Filter Order:** Changes → Duration → Departure → Arrival → Price Range → Carriers

## Filter Options

### 1. Changes (Stops)

**UI:** Preset chips (Direct, Up to 1, Any)

**State:**
```typescript
maxChanges: number | null;  // 0, 1, or null
```

**Logic:**
```typescript
if (filters.maxChanges !== null) {
  const stops = ticket.stops ?? 0;
  if (stops > filters.maxChanges) return false;
}
```

**Note:** Missing `stops` treated as 0 (direct route).

**Examples:**
- Direct → Shows only tickets with 0 stops
- Up to 1 → Shows tickets with 0 or 1 stop
- Any → Shows all tickets

### 2. Max Duration

**UI:** Preset chips (≤2h, ≤4h, ≤6h, Any)

**State:**
```typescript
maxDuration: number | null;  // in minutes: 120, 240, 360, or null
```

**Logic:**
```typescript
if (filters.maxDuration !== null) {
  if (!ticket.duration_minutes || ticket.duration_minutes > filters.maxDuration) {
    return false;
  }
}
```

**Note:** Tickets without `duration_minutes` are excluded when any max is set.

**Examples:**
- ≤2h → Shows tickets ≤ 120 minutes
- Any → Shows all tickets including those without duration

### 3. Departure Time

**UI:** Multi-select emoji chips

**State:**
```typescript
departureTimesOfDay: TimeOfDay[];  // ["night", "morning", "afternoon", "evening"]
```

**Time Ranges:**
- 🌙 Night: 00:00-06:00
- 🌅 Morning: 06:00-12:00
- ☀️ Afternoon: 12:00-18:00
- 🌆 Evening: 18:00-24:00

**Logic:**
```typescript
if (filters.departureTimesOfDay.length > 0) {
  const depTime = parseTime(ticket.departure_time); // minutes since midnight
  if (depTime === null) return false;
  const timeOfDay = getTimeOfDay(depTime);
  if (!timeOfDay || !filters.departureTimesOfDay.includes(timeOfDay)) return false;
}
```

**Examples:**
- [] (empty) → Shows all times
- ["morning"] → Shows tickets departing 06:00-12:00
- ["morning", "afternoon"] → Shows tickets departing 06:00-18:00

### 4. Arrival Time

**UI:** Multi-select emoji chips

**State:**
```typescript
arrivalTimesOfDay: TimeOfDay[];  // ["night", "morning", "afternoon", "evening"]
```

**Time Ranges:**
- 🌙 Night: 00:00-06:00
- 🌅 Morning: 06:00-12:00
- ☀️ Afternoon: 12:00-18:00
- 🌆 Evening: 18:00-24:00

**Logic:**
```typescript
if (filters.arrivalTimesOfDay.length > 0) {
  const arrTime = parseTime(ticket.arrival_time); // minutes since midnight
  if (arrTime === null) return false;
  const timeOfDay = getTimeOfDay(arrTime);
  if (!timeOfDay || !filters.arrivalTimesOfDay.includes(timeOfDay)) return false;
}
```

**Note:** Tickets with missing or unparseable `arrival_time` are excluded when arrival filter is active.

**Examples:**
- [] (empty) → Shows all arrival times
- ["morning"] → Shows tickets arriving 06:00-12:00
- ["afternoon", "evening"] → Shows tickets arriving 12:00-24:00

### 5. Price Range

**UI:** Two-handle range slider with value display

**State:**
```typescript
priceMin: number | null;  // null = dataset minimum
priceMax: number | null;  // null = dataset maximum
```

**Logic:**
```typescript
if (filters.priceMin !== null && ticket.price < filters.priceMin) return false;
if (filters.priceMax !== null && ticket.price > filters.priceMax) return false;
```

**Features:**
- Native HTML range inputs (no external dependencies)
- Two handles for min and max
- Automatic clamping (min ≤ max)
- Dynamic step size based on price range
- Visual track fill between handles
- Real-time price display above slider

**Examples:**
- Min: 50, Max: null → Shows tickets ≥ €50
- Min: null, Max: 100 → Shows tickets ≤ €100
- Min: 50, Max: 100 → Shows tickets €50-€100
- Slider at endpoints → Shows all tickets

### 6. Carriers

**UI:** Multi-select buttons (dynamically populated)

**State:**
```typescript
carriers: string[];  // ["Deutsche Bahn", "FlixBus", ...]
```

**Logic:**
```typescript
if (filters.carriers.length > 0) {
  if (!ticket.carrier || !filters.carriers.includes(ticket.carrier)) {
    return false;
  }
}
```

**Dynamic Generation:**
```typescript
const availableCarriers = getUniqueCarriers(modeFilteredTickets);
// Updates when mode changes to show only relevant carriers
```

**Examples:**
- [] (empty) → Shows all carriers
- ["Deutsche Bahn"] → Shows only DB tickets
- ["Deutsche Bahn", "FlixTrain"] → Shows DB or FlixTrain tickets

## UI Components

### Filter Button

**Location:** Below travel mode tabs, right of sort dropdown

**Features:**
- Filter icon
- Active filter count badge (1-5)
- Toggles filter panel

```tsx
<button onClick={() => setShowFilters(!showFilters)}>
  <FilterIcon />
  Filters
  {activeFilterCount > 0 && <Badge>{activeFilterCount}</Badge>}
</button>
```

### Filter Panel

**Visibility:** Controlled by `showFilters` boolean

**Layout:** Collapsible section below toolbar with all filter controls

**Clear Button:** Only shown when `activeFilterCount > 0`

```tsx
<button onClick={clearFilters}>
  Clear All Filters
</button>
```

## Pipeline Position

```
Raw Tickets
    ↓
Mode Filter (train/bus/flight)
    ↓
→ USER FILTERS ← [You are here]
    ↓
Sort
    ↓
Pagination
    ↓
Display
```

## State Management

```typescript
const [filters, setFilters] = useState<FilterState>({
  priceMin: null,
  priceMax: null,
  maxDuration: null,
  maxChanges: null,
  departureTimesOfDay: [],
  arrivalTimesOfDay: [],
  carriers: [],
});

const filteredTickets = useMemo(() => {
  return modeFilteredTickets.filter((ticket) => {
    // Apply all filters (cumulative AND logic)
    if (filters.priceMin !== null && ticket.price < filters.priceMin) return false;
    if (filters.priceMax !== null && ticket.price > filters.priceMax) return false;
    if (filters.maxDuration !== null && (!ticket.duration_minutes || ticket.duration_minutes > filters.maxDuration)) return false;
    if (filters.maxChanges !== null && (ticket.stops ?? 0) > filters.maxChanges) return false;
    if (filters.departureTimesOfDay.length > 0) {
      const depTime = parseTime(ticket.departure_time);
      if (!depTime || !filters.departureTimesOfDay.includes(getTimeOfDay(depTime)!)) return false;
    }
    if (filters.arrivalTimesOfDay.length > 0) {
      const arrTime = parseTime(ticket.arrival_time);
      if (!arrTime || !filters.arrivalTimesOfDay.includes(getTimeOfDay(arrTime)!)) return false;
    }
    if (filters.carriers.length > 0 && (!ticket.carrier || !filters.carriers.includes(ticket.carrier))) return false;
    return true;
  });
}, [modeFilteredTickets, filters]);
```

## Helper Functions

### Time Parsing

```typescript
// Generic time parser for both departure and arrival times
function parseTime(timeStr?: string): number | null {
  if (!timeStr) return null;
  
  // Try ISO: "2024-01-15T14:30:00"
  const isoMatch = timeStr.match(/T(\d{2}):(\d{2})/);
  if (isoMatch) {
    return parseInt(isoMatch[1], 10) * 60 + parseInt(isoMatch[2], 10);
  }
  
  // Try simple: "14:30"
  const timeMatch = timeStr.match(/^(\d{1,2}):(\d{2})/);
  if (timeMatch) {
    return parseInt(timeMatch[1], 10) * 60 + parseInt(timeMatch[2], 10);
  }
  
  return null;
}

// Backwards compatibility
function parseDepartureTime(timeStr?: string): number | null {
  return parseTime(timeStr);
}
```

### Time Categorization

```typescript
function getTimeOfDay(minutes: number): TimeOfDay | null {
  if (minutes >= 0 && minutes < 360) return "night";
  if (minutes >= 360 && minutes < 720) return "morning";
  if (minutes >= 720 && minutes < 1080) return "afternoon";
  if (minutes >= 1080 && minutes < 1440) return "evening";
  return null;
}
```

### Carrier Extraction

```typescript
function getUniqueCarriers(tickets: TicketOption[]): string[] {
  const carriers = new Set<string>();
  tickets.forEach((ticket) => {
    if (ticket.carrier) carriers.add(ticket.carrier);
  });
  return Array.from(carriers).sort();
}
```

## Active Filter Count

Counts how many filter categories are active (used for badge):

```typescript
const activeFilterCount = useMemo(() => {
  let count = 0;
  if (filters.priceMin !== null || filters.priceMax !== null) count++;
  if (filters.maxDuration !== null) count++;
  if (filters.maxChanges !== null) count++;
  if (filters.departureTimesOfDay.length > 0) count++;
  if (filters.arrivalTimesOfDay.length > 0) count++;
  if (filters.carriers.length > 0) count++;
  return count;
}, [filters]);
```

**Range:** 0-6 (one per filter category)

## Clear All Filters

Resets all filter state to default:

```typescript
const clearFilters = () => {
  setFilters({
    priceMin: null,
    priceMax: null,
    maxDuration: null,
    maxChanges: null,
    departureTimesOfDay: [],
    arrivalTimesOfDay: [],
    carriers: [],
  });
};
```

## Edge Cases

| Scenario | Behavior |
|----------|----------|
| Missing `duration_minutes` | Excluded when duration filter active, included when "Any" |
| Missing `stops` | Treated as `0` (direct route) |
| Missing `carrier` | Excluded when carrier filter active |
| Unparseable `departure_time` | Excluded when departure time-of-day filter active |
| Unparseable `arrival_time` | Excluded when arrival time-of-day filter active |
| Switch mode with carrier filter | Carrier list updates; previously selected carriers may not exist |
| Price slider at endpoints | Equivalent to no price filter (shows all prices) |

## Empty State

When filters eliminate all results:

```
[Filter icon]
No matches found
Try adjusting your filters
[Clear All Filters button]
```

Triggered when:
- `modeFilteredTickets.length > 0` (mode has tickets)
- `filteredTickets.length === 0` (filters removed them all)
- `activeFilterCount > 0` (filters are active)

## Performance

- **Time complexity:** O(n) per filter pass
- **Total:** O(n × f) where f = number of active filters (typically 1-3)
- **Typical dataset:** 10-100 tickets
- **Typical time:** <2ms on modern devices

## Testing Scenarios

### Changes
- Direct: Only tickets with `stops === 0`
- Up to 1: Tickets with `stops <= 1`
- Any: All tickets

### Duration
- ≤2h: Excludes 3h+ tickets and tickets without duration
- Any: Includes all tickets regardless of duration

### Departure Time
- Morning only: 06:00-12:00 departures
- Multiple: Union of selected time ranges (e.g., morning + afternoon = 06:00-18:00)
- Edge case: 05:59 (night) vs 06:00 (morning)

### Arrival Time
- Afternoon only: 12:00-18:00 arrivals
- Multiple: Union of selected time ranges
- Combined with departure: Can filter both independently (e.g., morning departure + evening arrival)
- Missing arrival_time: Excluded when arrival filter active

### Price
- Slider at min/max: Shows all prices (no filtering)
- Min adjusted: `{priceMin: 50, priceMax: max}` → ≥ €50
- Max adjusted: `{priceMin: min, priceMax: 100}` → ≤ €100
- Both adjusted: `{priceMin: 50, priceMax: 100}` → €50-€100
- Handles crossed: Automatically swaps to maintain min ≤ max

### Carriers
- Single: Only selected carrier
- Multiple: Any of selected carriers (OR logic)
- Mode switch: Carrier list updates automatically

### Combinations
- All filters: Cumulative AND logic (all must pass)
- Departure + Arrival: Can filter time windows on both ends (e.g., "leave in morning, arrive in evening")
- Price + Duration + Changes: Complex filters work together
- Clear filters: All results return

## Implementation

**File:** `frontend/components/chat/InlineTicketResults.tsx`

**Lines:** ~100 lines of filtering logic and UI

**Dependencies:** None (vanilla JavaScript)

**State size:** ~100 bytes (small filter object)

