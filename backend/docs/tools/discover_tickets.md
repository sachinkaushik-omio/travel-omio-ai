# Discover Tickets Tool

## Overview

The `discover_tickets` tool searches for available transportation options (bus, train, flight) between two locations on specific dates. It's the core search functionality that interfaces with the Omio Discovery API to retrieve real-time ticket availability and pricing.

## Purpose

After the conversation agent has resolved:
- Origin and destination positions (via `resolve_positions`)
- Travel dates (via `date_resolver`)
- Passenger details (from conversation)

The discover tickets tool performs the actual ticket search and returns actionable results that users can book.

## Tool Definition

**Tool Name**: `discover_tickets`

**Input Schema**: `SearchRequest`
```python
{
    # Required fields
    "origin_id": str,           # Position ID from resolve_positions
    "destination_id": str,      # Position ID from resolve_positions
    "departure_date": date,     # ISO date (YYYY-MM-DD)
    
    # Optional fields
    "return_date": date,                   # For round-trip searches
    "origin": str,                         # Human-readable name for summary
    "destination": str,                    # Human-readable name for summary
    "adults": int,                         # Default: 1
    "children": int,                       # Default: 0
    "infants": int,                        # Default: 0
    "locale": str,                         # Default: "en"
    "currency": str,                       # Default: "EUR"
    "travel_modes": str,                   # Default: "bus,train,flight"
    "outbound_time": str,                  # HH:MM format (optional)
    "inbound_time": str,                   # HH:MM format (optional)
    "travel_class": str,                   # Not currently used
    "allow_combined_schedules": bool,      # Auto-set for round trips
    
    # Advanced options
    "from_lat": float,                     # Alternative to origin_id
    "from_lon": float,
    "to_lat": float,                       # Alternative to destination_id
    "to_lon": float,
    "outbound_id": str,                    # For booking return leg
    "ab_test_parameters": str              # For A/B testing
}
```

**Output Schema**:
```python
{
    "results": [                    # Array of ticket options
        {
            "id": str,              # Unique ticket ID
            "price": float,         # Ticket price
            "currency": str,        # Price currency
            "carrier": str,         # Transportation provider
            "departure_time": str,  # ISO datetime
            "arrival_time": str,    # ISO datetime
            "duration_minutes": int,
            "travel_mode": str,     # "bus" | "train" | "flight"
            "booking_link": str,    # Deep link to checkout
            "segments": [...],      # Connection details
            "metadata": {...}       # Additional info
        },
        ...
    ],
    "summary": str                  # Human-readable search summary
}
```

## How It Works

### Search Flow

```
SearchRequest → API Client → Omio Discovery API → Parse Results
     ↓              ↓                  ↓                ↓
Position IDs  → HTTP POST → Real-time search → Ticket Options
  + Dates        /discover      across carriers     + Metadata
```

### API Client Logic

Location: `backend/app/clients/search_api.py`

1. **Request Building**:
   - Convert `SearchRequest` fields to API contract
   - Format dates as ISO strings
   - Build passenger breakdown
   - Apply defaults for missing fields

2. **API Call**:
   ```
   POST /api/v6/search_results
   Content-Type: application/json
   ```

3. **Response Processing**:
   - Parse JSON response
   - Map API ticket objects to `TicketOption` models
   - Extract pricing, timing, carrier info
   - Generate booking deep links
   - **Compute stops**: From each schedule's `segmentIDs` array, `stops = max(len(segmentIDs) - 1, 0)`. If `segmentIDs` is missing or invalid, defaults to 0 (direct).

4. **Result Filtering**:
   - Remove invalid/incomplete tickets
   - Sort by relevance (price, duration, departure time)
   - Limit results (typically top 10-20)

### Tool Wrapper Logic

Location: `backend/app/tools/tickets.py`

Beyond calling the API client, the tool wrapper:

1. **Generates Search Summary**:
   - Describes what was searched
   - Includes passenger breakdown
   - Mentions trip type (one-way vs round-trip)
   - Provides result count and travel modes
   - Suggests actions (click to book, try different dates)

2. **Handles Empty Results**:
   - Returns friendly "no tickets found" message
   - Suggests alternatives (different dates, nearby locations)

3. **Error Handling**:
   - Wraps API errors in `ToolExecutionError`
   - Preserves error context for LLM

## Ticket Result Schema

### TicketOption Model

```python
class TicketOption(BaseModel):
    id: str                              # Unique identifier
    price: float                         # Numeric price
    currency: str                        # ISO currency code
    carrier: str                         # Provider name
    departure_time: str                  # ISO 8601 datetime
    arrival_time: str                    # ISO 8601 datetime
    duration_minutes: int                # Total journey time
    travel_mode: Optional[str]           # "bus" | "train" | "flight"
    booking_link: Optional[str]          # Deep link to booking page
    stops: int                           # Number of stops/transfers (0 = direct, computed from segmentIDs)
    segments: Optional[List[dict]]       # Connection details
    metadata: Optional[dict]             # Raw API response data
```

### Booking Links

Booking links are deep links to the Omio booking flow:

```
https://www.omio.com/booking/results/{ticket_id}?
  utm_source=ai_agent
  &utm_medium=chat
  &utm_campaign=travel_assistant
```

Clicking the link:
1. Takes user to pre-filled booking page
2. Preserves ticket selection
3. User reviews and completes payment
4. Attribution tracked via UTM parameters

## Usage in Conversation

### Example 1: One-Way Search

**User**: "Show me tickets from Berlin to Paris on December 20th for 2 adults"

**Previous Tool Calls**:
1. `resolve_positions` → Got origin_id, destination_id
2. `date_resolver` → Got departure_date

**Tool Input**:
```json
{
  "origin_id": "c|52.52437|13.41053|Berlin|berlin",
  "destination_id": "c|48.85341|2.34880|Paris|paris",
  "departure_date": "2025-12-20",
  "adults": 2,
  "origin": "Berlin",
  "destination": "Paris"
}
```

**Tool Output**:
```json
{
  "results": [
    {
      "id": "ticket_123",
      "price": 89.99,
      "currency": "EUR",
      "carrier": "Eurostar",
      "departure_time": "2025-12-20T08:30:00Z",
      "arrival_time": "2025-12-20T12:45:00Z",
      "duration_minutes": 255,
      "travel_mode": "train",
      "booking_link": "https://omio.com/booking/..."
    },
    {
      "id": "ticket_124",
      "price": 45.50,
      "currency": "EUR",
      "carrier": "FlixBus",
      "departure_time": "2025-12-20T10:00:00Z",
      "arrival_time": "2025-12-20T23:30:00Z",
      "duration_minutes": 810,
      "travel_mode": "bus",
      "booking_link": "https://omio.com/booking/..."
    }
  ],
  "summary": "Searched Berlin → Paris for 2025-12-20, one-way, 2 adults. Found 2 option(s) across train, bus in the cards above. Click on price button to know more and book."
}
```

**LLM Response**: Presents options in formatted cards, highlighting price/duration trade-offs

### Example 2: Round-Trip Search

**Tool Input**:
```json
{
  "origin_id": "...",
  "destination_id": "...",
  "departure_date": "2025-12-20",
  "return_date": "2025-12-27",
  "adults": 1,
  "allow_combined_schedules": true
}
```

**Behavior**:
- API searches for compatible outbound + return combinations
- Results include both legs
- Pricing is for complete round trip

### Example 3: No Results

**Tool Output**:
```json
{
  "results": [],
  "summary": "Searched Berlin → Paris for 2025-12-20, one-way, 1 adult. No tickets found. Try different dates or nearby locations?"
}
```

**LLM Action**: Suggests alternatives to user

## Search Parameters

### Passenger Types

**Adults** (age 18+)
- Minimum: 1
- No maximum enforced
- Full fare

**Children** (typically age 4-17)
- Discount fare
- May require adult accompaniment
- Age validation by carrier

**Infants** (typically age 0-3)
- Often free or minimal charge
- Must be with adult (lap seat)
- Limited availability

**Validation**:
```python
@field_validator("adults")
def _validate_adults(cls, v: int) -> int:
    if v < 1:
        raise ValueError("adults must be >= 1")
    return v
```

### Travel Modes

Comma-separated list: `"bus,train,flight"`

**Supported Modes**:
- `bus`: Long-distance buses (FlixBus, BlaBlaBus, etc.)
- `train`: Intercity trains (Eurostar, ICE, TGV, etc.)
- `flight`: Airlines (budget and legacy carriers)

**Mode Filtering**:
To search only trains:
```json
{"travel_modes": "train"}
```

### Time Preferences

**Outbound Time** (`outbound_time`):
- Format: "HH:MM" (24-hour)
- Example: "08:00" for morning departures
- Filters results to departures after this time

**Inbound Time** (`inbound_time`):
- Same format
- Only used for round trips
- Filters return leg departures

### Locale & Currency

**Locale**:
- Affects carrier names, city names
- Supported: "en", "de", "fr", "es", "it", etc.
- Default: "en"

**Currency**:
- Affects pricing display
- Supported: "EUR", "USD", "GBP", etc.
- Default: "EUR"
- Conversion rates applied server-side

## Integration with Frontend

### Ticket Display

The frontend (`InlineTicketResults.tsx`) receives the results array and renders:

1. **Ticket Cards**: Visual cards with:
   - Carrier logo
   - Departure/arrival times
   - Duration (with transfer count)
   - Price with currency
   - Travel mode icon

2. **Booking Button**: "See Details" button with booking_link

3. **Sorting/Filtering**: Client-side UI for:
   - Sort by price
   - Sort by duration
   - Filter by travel mode

### Slot State Synchronization

The chat route (`backend/app/routes/chat.py`) extracts search parameters from tool input and updates slot state:

```python
if tool_name == "discover_tickets":
    slots.origin_id = request_data["origin_id"]
    slots.destination_id = request_data["destination_id"]
    slots.departure_date = request_data["departure_date"]
    slots.return_date = request_data.get("return_date")
    slots.adults = request_data["adults"]
    slots.children = request_data["children"]
    slots.infants = request_data["infants"]
```

This ensures search criteria persist for follow-up queries like "Show me earlier trains".

## Technical Implementation

### API Contract

**Endpoint**: `POST {omio_base_url}/api/v6/search_results`

**Request Headers**:
```
Content-Type: application/json
X-Api-Key: {discovery_api_key}
```

**Request Body**:
```json
{
  "origin_id": "string",
  "destination_id": "string",
  "departure_date": "2025-12-20",
  "return_date": "2025-12-27",
  "adults": 1,
  "children": 0,
  "infants": 0,
  "locale": "en",
  "currency": "EUR",
  "travel_modes": ["bus", "train", "flight"]
}
```

**Response**: Array of ticket objects (see TicketOption schema)

### Error Codes

- **400**: Invalid request parameters
- **401**: Missing or invalid API key
- **404**: No route found between locations
- **429**: Rate limit exceeded
- **500**: Service error

### Performance

**Typical Search Time**:
- Simple one-way: 1-3 seconds
- Round-trip: 2-5 seconds
- Multi-leg complex: 5-10 seconds

**Optimization**:
- Use `limit` parameter to cap results
- Cache frequent searches (popular routes)
- Consider async/background search for slow queries

## Testing

### Unit Tests

Location: `backend/tests/test_tools.py`

**Tests**:
- `test_search_tickets_tool_success`: Validates result format
- `test_search_tickets_tool_wraps_errors`: Error handling

**Mocking Strategy**:
```python
async def fake_search_tickets(request, settings=None):
    return [TicketOption(...mock data...)]

monkeypatch.setattr("app.tools.tickets", "search_tickets", fake_search_tickets)
```

### Integration Tests

Location: `backend/tests/integration/test_tools_live.py`

**Test**: `test_live_resolve_positions_then_search_next_week`
- Full end-to-end flow
- Real API calls
- Berlin → London next week
- Requires `RUN_LIVE_TOOLS=1`

### API Client Tests

Location: `backend/tests/test_search_api.py`

**Tests**:
- `test_search_tickets_builds_contract_params_and_defaults`
- `test_search_tickets_round_trip_defaults_allow_combined`
- `test_search_tickets_maps_ticket_fields_including_booking_link`

## Common Issues & Solutions

### Issue: No tickets found for valid route

**Possible Causes**:
1. Date too far in future (tickets not released yet)
2. Date in past
3. No service on that specific date (holidays, etc.)
4. Route exists but not in Omio's network

**Solutions**:
- Try nearby dates
- Try nearby cities
- Check if route is realistic (too far, no direct service)

### Issue: Prices seem wrong

**Causes**:
1. Currency conversion issue
2. Dynamic pricing (prices changed)
3. Cached stale data

**Solutions**:
- Verify currency parameter
- Check timestamp of search
- Prices on booking page are authoritative

### Issue: Booking link doesn't work

**Causes**:
1. Ticket sold out between search and click
2. Session expired
3. Link formatting issue

**Solutions**:
- Regenerate search (tickets may be dynamic)
- Booking links have TTL (typically 15-30 minutes)
- Fall back to manual search on Omio.com

### Issue: Slow searches

**Causes**:
1. Complex multi-leg routes
2. Many carriers to query
3. Peak traffic times
4. API service degradation

**Solutions**:
- Add timeout handling (abort after 10s)
- Show loading indicator to user
- Cache popular routes
- Limit travel_modes for faster results

## Future Enhancements

### 1. Price Alerts

Monitor price changes and notify user:
- "Price dropped to €45 for Berlin-Paris on Dec 20!"

### 2. Smart Recommendations

Suggest alternatives:
- "Leaving 2 hours earlier saves €30"
- "Taking train instead of flight saves 1 hour total (considering airport time)"

### 3. Multi-City Search

Support complex itineraries:
- Berlin → Paris → London → Berlin

### 4. Flexible Dates

"Show me cheapest day next week":
- Search multiple dates
- Present price calendar

### 5. Seat Selection

Integrate seat map and preferences:
- Window vs aisle
- Quiet car
- Extra legroom

### 6. Carbon Footprint

Show environmental impact:
- "Train: 5kg CO2, Flight: 50kg CO2"
- Help users make sustainable choices

## Related Documentation

- **Positions Tool**: [`resolve_positions.md`](./resolve_positions.md) - How to get position IDs
- **Date Resolver**: [`date_resolver.md`](./date_resolver.md) - How to parse travel dates
- **API Details**: [Original discover_tickets.md](../discover_tickets.md) - Deep dive into Discovery API

