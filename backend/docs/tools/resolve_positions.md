# Resolve Positions Tool

## Overview

The `resolve_positions` tool converts human-readable location names (like "Berlin", "London", "JFK Airport") into backend position IDs required by the ticket search API. It acts as a location lookup service, bridging natural language location references with the structured identifiers used by the Omio Discovery API.

## Purpose

Users express locations naturally:
- "I want to go from Berlin to Paris"
- "Show me tickets to London"
- "Flights from JFK to LAX"

The positions resolver:
1. Takes location names/phrases
2. Queries the positions service/database
3. Returns normalized position IDs that uniquely identify locations
4. Handles ambiguity when multiple matches exist

## Tool Definition

**Tool Name**: `resolve_positions`

**Input Schema**: `PositionLookupRequest`
```python
{
    "origin": str,       # Optional: Origin location name
    "destination": str   # Optional: Destination location name
}
```

At least one field must be provided. Both can be provided to resolve both locations in a single call.

**Output Schema**: `PositionResolution`
```python
{
    "origin_id": str,        # Resolved origin position ID (or null)
    "destination_id": str,   # Resolved destination position ID (or null)
    "raw": dict             # Raw API response with additional metadata
}
```

## How It Works

### High-Level Flow

```
User Input → Tool Request → API Client → Positions Service
   ↓              ↓              ↓              ↓
"Berlin"  → {origin: "Berlin"} → GET /suggest → [{id: "..."}]
                                                      ↓
                                                Position ID
```

### API Client Logic

Location: `backend/app/clients/positions_api.py`

1. **Separate Resolution**: Each location (origin/destination) is resolved independently

2. **API Call**: For each location name:
   ```
   GET /positions/suggest/?locale=en&term={location}&limit=1
   ```

3. **Response Parsing**:
   - Takes the **first result** from suggestions
   - Extracts `id` field as the position ID
   - Stores full response in `raw` for debugging

4. **Error Handling**:
   - HTTP errors → Raises exception with status code
   - Empty results → Returns null for that position
   - Invalid response format → Raises parsing error

### Position ID Format

Position IDs are opaque identifiers provided by the backend service. Examples:
- Cities: `"c|47.37794|8.54226|Zürich|zurich"`
- Airports: `"a|40.63980|-73.77890|JFK|new-york"`
- Stations: `"s|48.84388|2.37479|Paris Gare de Lyon|paris"`

**Important**: Position IDs should be treated as opaque strings. Don't parse or construct them manually.

## Usage in Conversation

### Example 1: Both Origin and Destination

**User**: "I need tickets from Berlin to Paris"

**Tool Input**:
```json
{
  "origin": "Berlin",
  "destination": "Paris"
}
```

**API Calls**:
1. `GET /positions/suggest/?term=Berlin&limit=1`
2. `GET /positions/suggest/?term=Paris&limit=1`

**Tool Output**:
```json
{
  "origin_id": "c|52.52437|13.41053|Berlin|berlin",
  "destination_id": "c|48.85341|2.34880|Paris|paris",
  "raw": {
    "origin_response": [...],
    "destination_response": [...]
  }
}
```

### Example 2: Only Destination

**User**: "Show me tickets to London"

**Tool Input**:
```json
{
  "origin": null,
  "destination": "London"
}
```

**Tool Output**:
```json
{
  "origin_id": null,
  "destination_id": "c|51.50853|-0.12574|London|london",
  "raw": {...}
}
```

LLM will need to follow up to ask for origin, or use slot state if already known.

### Example 3: Ambiguous Location

**User**: "I want to go to Paris"

If there are multiple "Paris" locations (Paris France, Paris Texas, etc.), the API returns the most popular/relevant one first (typically based on population, travel frequency).

**Current Behavior**: Takes first result
**Future Enhancement**: Could return multiple options for LLM to disambiguate

## API Configuration

### Environment Variables

```bash
# Positions service endpoint
POSITIONS_SERVICE_URL=https://api.omio.com/nemo/positions

# Optional: API key if required
DISCOVERY_API_KEY=your_api_key_here
```

### Settings Object

Configured in `backend/app/config.py`:

```python
class Settings(BaseSettings):
    positions_service_url: str = "https://api.omio.com/nemo/positions"
    discovery_api_key: Optional[str] = None
```

## Technical Implementation

### Tool Wrapper

Location: `backend/app/tools/positions.py`

```python
@tool("resolve_positions", return_direct=False)
async def resolve_positions_tool(
    request: PositionLookupRequest,
    settings: Optional[Settings] = None
) -> Dict[str, Any]:
    """
    Resolve origin/destination names to backend position IDs
    required for search.
    """
    settings = _resolve_settings(settings)
    try:
        resolution = await resolve_positions(request, settings=settings)
        return resolution.model_dump(mode='json')
    except Exception as exc:
        raise ToolExecutionError(f"resolve_positions failed: {exc}")
```

**Key Points**:
- Async tool (makes HTTP requests)
- Accepts optional settings for testing/configuration
- Error wrapping for clean LLM error messages
- Returns JSON-serializable dict (Pydantic model dump)

### API Client

Location: `backend/app/clients/positions_api.py`

**Core Function**:
```python
async def resolve_positions(
    payload: PositionLookupRequest,
    settings: Optional[Settings] = None
) -> PositionResolution:
    """
    Resolve location names to position IDs via positions API.
    """
```

**Request Flow**:
1. Build API URL with query parameters
2. Make async GET request via `httpx`
3. Parse JSON response
4. Extract first result's ID
5. Return `PositionResolution` object

**HTTP Client**:
- Uses `httpx.AsyncClient` for async I/O
- Timeout: 10 seconds per request
- Follow redirects: Yes
- Compression: Accepts gzip/deflate

### Response Model

```python
class PositionResolution(BaseModel):
    origin_id: Optional[str] = None
    destination_id: Optional[str] = None
    raw: Dict[str, Any] = Field(default_factory=dict)
```

The `raw` field preserves the full API response for:
- Debugging
- Additional metadata (lat/lon, alternative names, etc.)
- Future enhancements (disambiguation, confidence scores)

## Error Handling

### HTTP Errors

```python
if response.status_code != 200:
    raise RuntimeError(
        f"Positions API error: {response.status_code} - {response.text}"
    )
```

Common error codes:
- **404**: Endpoint not found (misconfigured URL)
- **401/403**: Authentication failed (check API key)
- **429**: Rate limit exceeded
- **500**: Service error

### Empty Results

If API returns empty array `[]`:
- Position ID set to `None`
- No error raised (valid scenario)
- LLM can ask user to clarify or try different spelling

### Network Errors

- Timeout after 10 seconds
- Connection errors bubble up as exceptions
- Tool wrapper converts to `ToolExecutionError` for LLM

## Integration with Conversation Flow

### Typical Call Sequence

1. **User mentions locations**: "Berlin to Paris"
2. **LLM extracts location names** from user message
3. **LLM calls `resolve_positions`** with extracted names
4. **Tool returns position IDs**
5. **LLM stores IDs in slot state** for later use
6. **LLM calls `date_resolver`** for travel date
7. **LLM calls `discover_tickets`** with position IDs + date

### Slot State Integration

The chat route (`backend/app/routes/chat.py`) automatically extracts position data from tool execution:

```python
def _update_slots_from_tool(slots, tool_name, tool_input, tool_output):
    if tool_name == "resolve_positions":
        # Extract origin/destination names from input
        if tool_input.get("origin"):
            slots.origin = tool_input["origin"]
        if tool_input.get("destination"):
            slots.destination = tool_input["destination"]
        
        # Extract position IDs from output
        if tool_output.get("origin_id"):
            slots.origin_id = tool_output["origin_id"]
        if tool_output.get("destination_id"):
            slots.destination_id = tool_output["destination_id"]
```

This ensures position data persists across conversation turns.

## Testing

### Unit Tests

Location: `backend/tests/test_tools.py`

**Tests**:
- `test_resolve_positions_tool_success`: Mocks API and verifies ID extraction
- `test_resolve_positions_tool_wraps_errors`: Ensures errors are properly wrapped

**Running Tests**:
```bash
pytest tests/test_tools.py::test_resolve_positions_tool_success -v
```

### Integration Tests

Location: `backend/tests/integration/test_tools_live.py`

**Test**: `test_live_resolve_positions_then_search_next_week`
- Makes real API calls
- Verifies Berlin → London resolution
- Chains with ticket search
- **Skipped by default** (requires `RUN_LIVE_TOOLS=1`)

**Running Live Tests**:
```bash
export RUN_LIVE_TOOLS=1
export POSITIONS_SERVICE_URL=https://api.omio.com/nemo/positions
export DISCOVERY_API_KEY=your_key
pytest tests/integration/test_tools_live.py -v
```

## Performance Considerations

### API Latency

- Typical response time: 100-300ms per location
- Two locations = two sequential API calls
- Total time: 200-600ms

### Optimization Opportunities

1. **Parallel Requests**: Resolve origin/destination concurrently
   ```python
   origin_task = asyncio.create_task(resolve_single(origin))
   dest_task = asyncio.create_task(resolve_single(destination))
   results = await asyncio.gather(origin_task, dest_task)
   ```

2. **Caching**: Cache popular location → ID mappings
   - "Berlin" → ID rarely changes
   - TTL: 24 hours
   - Reduces API load

3. **Batch API**: If positions service supports batch queries

### Rate Limiting

Monitor for 429 responses. If hit:
- Implement exponential backoff
- Add rate limit tracking
- Consider caching more aggressively

## Common Issues & Solutions

### Issue: Tool returns null position IDs

**Causes**:
1. Location name not recognized by API
2. Typo in location name
3. Very obscure location

**Solutions**:
- LLM asks user to clarify: "I couldn't find that location. Could you provide more details or try a nearby major city?"
- Try alternative spellings
- Suggest popular alternatives

### Issue: Wrong location resolved

**Example**: User wants "Paris, Texas" but gets "Paris, France"

**Current Behavior**: API returns most popular match (Paris, France)

**Potential Solutions**:
1. Add country/region hint: "Paris, Texas, USA"
2. Return top N results for disambiguation
3. Add confidence score threshold

### Issue: API authentication errors (401/403)

**Cause**: Missing or invalid `DISCOVERY_API_KEY`

**Solution**:
```bash
# Set in environment
export DISCOVERY_API_KEY=your_actual_key

# Or in .env file
DISCOVERY_API_KEY=your_actual_key
```

### Issue: Timeout errors

**Cause**: Slow network or service

**Solutions**:
1. Increase timeout in client config
2. Add retry logic
3. Implement circuit breaker pattern

## Future Enhancements

### 1. Disambiguation Support

Return multiple matches when ambiguous:

```python
{
  "origin_candidates": [
    {"id": "...", "name": "Paris, France", "confidence": 0.95},
    {"id": "...", "name": "Paris, Texas", "confidence": 0.05}
  ]
}
```

LLM can present options to user.

### 2. Fuzzy Matching

Handle typos and approximate matches:
- "Berln" → "Berlin"
- "Pris" → "Paris"

### 3. Multi-language Support

Accept and resolve locations in multiple languages:
- "München" → Munich
- "東京" → Tokyo

### 4. Location Type Filtering

Allow specifying location type:
- Cities only
- Airports only
- Train stations only

### 5. Geolocation

Resolve based on user's current location:
- "Show me tickets to Paris from my location"
- Requires frontend to pass user coordinates

## API Contract

### Request Format

```
GET /positions/suggest/?locale={locale}&term={term}&limit={limit}
```

**Parameters**:
- `locale`: Language code (e.g., "en", "de", "fr")
- `term`: Search term (location name)
- `limit`: Max results to return

### Response Format

```json
[
  {
    "id": "c|52.52437|13.41053|Berlin|berlin",
    "name": "Berlin",
    "type": "city",
    "country": "Germany",
    "lat": 52.52437,
    "lon": 13.41053,
    "relevance": 0.99
  },
  ...
]
```

**Required Fields**:
- `id`: Position identifier (used for ticket search)
- `name`: Display name

**Optional Fields**:
- `type`: Location type (city/airport/station)
- `country`: Country name
- `lat`, `lon`: Coordinates
- `relevance`: Match confidence score

