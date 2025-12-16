# Date Resolver Tool

## Overview

The `date_resolver` tool converts relative date phrases (like "tomorrow", "next week", "in 3 days") into concrete ISO date strings that can be used for ticket searches. It uses an **LLM with structured output** to flexibly parse natural language date references, making it adaptable to variations, typos, and conversational phrasing.

## Purpose

Users naturally express dates in relative terms:
- "I want to travel tomorrow"
- "Can I get tickets for next Friday?"
- "Show me options for this weekend"
- "I'm planning a trip in March"
- "How about like, maybe in three days or so?"

The date resolver interprets these phrases and resolves them to specific dates based on the current date/time and user's timezone, handling variations that rigid pattern matching cannot.

## Tool Definition

**Tool Name**: `date_resolver`

**Input Schema**: `DateResolverRequest`
```python
{
    "text": str,                      # Required: Date phrase or sentence
    "anchor_datetime_utc": str,       # Optional: ISO datetime for "now" (defaults to server time)
    "timezone": str,                  # Optional: IANA timezone (default: "UTC")
    "interpretation": str             # Optional: How to interpret ambiguous phrases
}
```

**Output Schema**: `DateResolverResponse`
```python
{
    "start_date": str,                # ISO date (YYYY-MM-DD) or null
    "end_date": str,                  # ISO date for ranges, null for single dates
    "resolution_type": str,           # "single_date" | "date_range" | "unresolved"
    "interpretation_used": str,       # The interpretation strategy used
    "timezone_used": str,             # The timezone used for resolution
    "needs_clarification": bool,      # True if range is too broad
    "clarification_question": str,    # Suggested question for user (if needs_clarification)
    "matched_pattern": str            # Debug: which pattern matched (can be "llm_parsed", etc.)
}
```

## Common Patterns

The LLM can handle many date patterns flexibly. Examples (not exhaustive):

### 1. Absolute Dates

**ISO Dates**
- Pattern: `YYYY-MM-DD`
- Example: "2025-12-25"
- Result: Single date

**Month Names**
- Patterns: "January", "February", ..., "December" (full names and 3-letter abbreviations)
- Example: "I want to travel in March"
- Result: Date range for entire month (March 1 - March 31)
- Smart year resolution:
  - If month is same/after current month → same year
  - If month is before current month → next year
  - Example: Asking for "March" in December → March of next year

### 2. Relative Dates

**Simple Offsets**
- `"today"` → Current date
- `"tomorrow"` → Current date + 1 day

**In N Days/Weeks**
- Pattern: `in N day(s)` or `in N week(s)`
- Examples: "in 3 days", "in 2 weeks", "in 1 week"
- Result: Single date (anchor + N days/weeks)

**Next Weekday**
- Pattern: `next Monday`, `next Tuesday`, etc.
- Abbreviations: `Mon`, `Tue`, `Wed`, `Thu`, `Fri`, `Sat`, `Sun`
- Result: Next occurrence of that weekday
- Example: On Sunday, "next Monday" → tomorrow (Monday)

### 3. Range Patterns

**This Week**
- Pattern: `"this week"`
- Result: Remaining days of current week (today through Sunday)
- Sets `needs_clarification=True` for LLM to pick specific date

**This Weekend**
- Pattern: `"this weekend"`
- Result: Upcoming Saturday-Sunday
- If today is Saturday/Sunday → this weekend
- Otherwise → next Saturday-Sunday

**Next Week**
- Pattern: `"next week"`
- Interpretation options (configurable):
  - `ROLLING_7_DAYS` (default): Tomorrow through 7 days out
  - `CALENDAR_WEEK_MON`: Next Monday-Sunday week
  - `CALENDAR_WEEK_SUN`: Next Sunday-Saturday week
- Sets `needs_clarification=True`

**End of Month**
- Pattern: `"end of month"`
- Result: Last day of current month (single date)

**Next Month**
- Pattern: `"next month"`
- Result: Entire next month (date range)
- Handles year boundaries (December → January of next year)

### 4. Unresolved Patterns

Patterns that **cannot** be resolved (return `resolution_type="unresolved"`):
- Time-only references: "tonight", "this evening", "tomorrow afternoon"
- Past dates: "yesterday", "last week", "last month"
- Vague terms: "soon", "later", "sometime"
- Unrecognized phrases

## Technical Implementation

### Core Logic Location

- **Tool wrapper**: `backend/app/tools/date_resolver.py`
- **Business logic**: `backend/app/graph/date_resolver.py`
- **LLM prompt**: `backend/app/prompts/date_resolver_prompt.md`
- **Schemas**: `backend/app/schemas/tool_requests.py`

### LLM-Based Resolution

The resolver uses **ChatOpenAI with structured output** (`with_structured_output()`) to ensure the LLM returns a valid `DateResolverResponse`:

1. **Prompt Loading**: The system prompt is loaded from `backend/app/prompts/date_resolver_prompt.md` at module import time
2. **Prompt Construction**: The loaded prompt instructs the LLM on how to parse dates, handle ranges, and when to return unresolved
3. **Structured Output**: LangChain's `with_structured_output()` forces the LLM to return a valid Pydantic model
4. **Validation**: The response is validated; invalid outputs fall back to `UNRESOLVED`
5. **Error Handling**: LLM failures (API errors, timeouts) fall back to a safe `UNRESOLVED` response with a helpful clarification question

**Key advantages over regex patterns:**
- Handles variations: "in three days", "3 days from now", "three days ahead"
- Tolerates typos: "tommorow", "nexxt Friday"
- Understands context: "I want to travel... maybe like in 3 days or so?"

### Timezone Handling

- **User Timezone Propagation**: The frontend auto-detects the user's IANA timezone (`Intl.DateTimeFormat().resolvedOptions().timeZone`) and sends it with each chat message
- **Persistence**: Timezone is stored in `ConversationMetadata` and persists across turns
- **Prompt Injection**: Each turn includes a dynamic system message with:
  - Current UTC time
  - User timezone (e.g., "User timezone: America/Los_Angeles")
- **Tool Input**: The agent passes `timezone` and `anchor_datetime_utc` to `date_resolver` based on this context
- **Resolution**: The LLM interprets "today", "tomorrow", etc. correctly for the user's timezone

**Example flow:**
```
Frontend: Detects timezone "America/Los_Angeles"
Backend: Stores in metadata.timezone
Agent: Sees "User timezone: America/Los_Angeles" in system context
Agent: Calls date_resolver(text="tomorrow", timezone="America/Los_Angeles", anchor_datetime_utc="2025-12-15T10:00:00Z")
LLM: Resolves "tomorrow" to 2025-12-16 (accounting for timezone)
```

### Anchor Datetime

- **Default**: If `anchor_datetime_utc` is not provided, the resolver uses the current server time (`datetime.now(timezone.utc)`)
- **Explicit Anchor**: The agent should pass the current UTC time (from the system context) as `anchor_datetime_utc` for consistency
- **Format**: ISO 8601 with timezone (e.g., `2025-12-15T10:00:00Z`)

### Interpretation Preferences

For ambiguous phrases like "next week", the `interpretation` field controls how the LLM resolves them:

- `ROLLING_7_DAYS` (default): Tomorrow through 7 days out
- `CALENDAR_WEEK_MON`: Next Monday-Sunday calendar week
- `CALENDAR_WEEK_SUN`: Next Sunday-Saturday calendar week

The agent typically uses the default unless the user explicitly requests a different interpretation.

## Usage in Agent Workflow

### 1. Agent Context

The agent receives timezone context in the system prompt:
```
Current UTC time: 2025-12-15T10:00:00Z
User timezone: America/Los_Angeles
```

### 2. Tool Invocation

When the user mentions a date, the agent calls:
```python
date_resolver(
    text="next Friday",
    anchor_datetime_utc="2025-12-15T10:00:00Z",
    timezone="America/Los_Angeles",
    interpretation="rolling_7_days"
)
```

### 3. Response Handling

**Single Date:**
```json
{
  "start_date": "2025-12-19",
  "end_date": null,
  "resolution_type": "single_date",
  "needs_clarification": false
}
```
→ Agent uses `start_date` directly for ticket search

**Date Range:**
```json
{
  "start_date": "2025-12-15",
  "end_date": "2025-12-21",
  "resolution_type": "date_range",
  "needs_clarification": true,
  "clarification_question": "I found dates from 2025-12-15 to 2025-12-21. Which day would you prefer?"
}
```
→ Agent uses `start_date` as default and mentions the assumption briefly (per system prompt guidance)

**Unresolved:**
```json
{
  "start_date": null,
  "end_date": null,
  "resolution_type": "unresolved",
  "needs_clarification": true,
  "clarification_question": "I couldn't understand the date reference. Could you provide a specific date?"
}
```
→ Agent asks the clarification question to the user

## Testing

The `date_resolver` tool has comprehensive test coverage with both **unit tests** (mocked LLM) and **integration tests** (live LLM calls).

### Unit Tests (Fast, No API Calls)

**Location**: `backend/tests/test_date_resolver.py`

**Coverage**: 13 test cases covering:
- ✅ Simple phrases ("today", "tomorrow")
- ✅ Relative offsets ("in 3 days", "in 2 weeks")
- ✅ Date ranges ("next week", "this weekend")
- ✅ ISO dates ("2025-12-25")
- ✅ Unresolved phrases ("sometime soon", "yesterday")
- ✅ Timezone propagation
- ✅ Interpretation preferences
- ✅ LLM failure fallback
- ✅ Invalid response handling
- ✅ Prompt construction validation
- ✅ Flexible/conversational phrasing

**How it works**: Uses `unittest.mock` to mock the LLM, avoiding live API calls in CI:

```python
from unittest.mock import patch

@pytest.fixture
def mock_llm():
    with patch("app.graph.date_resolver._build_llm") as mock_build:
        mock_llm_instance = MagicMock()
        mock_build.return_value = mock_llm_instance
        yield mock_llm_instance

def test_resolve_tomorrow(mock_llm):
    expected_response = DateResolverResponse(
        start_date=date(2025, 12, 15),
        end_date=None,
        resolution_type=ResolutionType.SINGLE_DATE,
        ...
    )
    mock_llm.with_structured_output.return_value.invoke.return_value = expected_response
    
    request = DateResolverRequest(text="tomorrow", ...)
    response = resolve_date(request)
    
    assert response.start_date == date(2025, 12, 15)
```

**Run unit tests:**
```bash
# Run all date_resolver unit tests
pytest backend/tests/test_date_resolver.py -v

# Run specific test
pytest backend/tests/test_date_resolver.py::test_resolve_tomorrow -v

# Run with coverage
pytest backend/tests/test_date_resolver.py --cov=app.graph.date_resolver --cov-report=term-missing
```

### Integration Tests (Live LLM Calls)

**Location**: `backend/tests/integration/test_tools_live.py`

**Coverage**: 9 test cases covering:
- ✅ Simple phrases with real LLM
- ✅ Relative offsets validation
- ✅ Weekday references ("next Monday")
- ✅ Date ranges ("next week", "this weekend")
- ✅ Explicit ISO dates
- ✅ Unresolved phrases fallback
- ✅ **Flexible phrasing** ("umm like maybe in three days or so") 🎯
- ✅ **Timezone awareness** (different timezones at same UTC time) 🌍

**Prerequisites:**
1. Set `RUN_LIVE_TOOLS=1` environment variable
2. Set `OPENAI_API_KEY` with a valid OpenAI API key
3. Ensure `OPENAI_MODEL` is configured (default: `gpt-5.2`)

**Run integration tests:**

```bash
# Run all date_resolver integration tests
export RUN_LIVE_TOOLS=1
export OPENAI_API_KEY=sk-...
pytest backend/tests/integration/test_tools_live.py -k date_resolver -v

# Run specific integration test
RUN_LIVE_TOOLS=1 pytest backend/tests/integration/test_tools_live.py::test_live_date_resolver_simple_phrases -v

# Run all integration tests (including other tools)
RUN_LIVE_TOOLS=1 pytest backend/tests/integration/test_tools_live.py -v
```

**Example output:**
```
tests/integration/test_tools_live.py::test_live_date_resolver_simple_phrases PASSED
tests/integration/test_tools_live.py::test_live_date_resolver_relative_offsets PASSED
tests/integration/test_tools_live.py::test_live_date_resolver_weekday_references PASSED
tests/integration/test_tools_live.py::test_live_date_resolver_date_ranges PASSED
tests/integration/test_tools_live.py::test_live_date_resolver_iso_dates PASSED
tests/integration/test_tools_live.py::test_live_date_resolver_unresolved_phrases PASSED
tests/integration/test_tools_live.py::test_live_date_resolver_flexible_phrasing PASSED
tests/integration/test_tools_live.py::test_live_date_resolver_timezone_awareness PASSED
```

### Test Configuration

**Environment Variables:**
```bash
# Required for integration tests
export RUN_LIVE_TOOLS=1              # Enable live API calls
export OPENAI_API_KEY=sk-...         # Your OpenAI API key

# Optional configuration
export OPENAI_MODEL=gpt-4            # Override model (default: gpt-5.2)
export OPENAI_REASONING_EFFORT=low   # Control reasoning effort
```

**pytest.ini / pyproject.toml:**
```toml
[tool.pytest.ini_options]
markers = [
    "integration: marks tests as integration (requires live services)",
    "asyncio: marks tests as async",
]
```

### Running Tests in CI/CD

**GitHub Actions example:**
```yaml
# Unit tests (always run, no API key needed)
- name: Run unit tests
  run: pytest backend/tests/test_date_resolver.py -v

# Integration tests (only on main branch or with secret)
- name: Run integration tests
  if: github.ref == 'refs/heads/main'
  env:
    RUN_LIVE_TOOLS: "1"
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
  run: pytest backend/tests/integration/test_tools_live.py -k date_resolver -v
```

### Test Strategy

| Test Type | When to Run | Purpose |
|-----------|-------------|---------|
| **Unit Tests** | Every commit, in CI | Fast feedback, validate logic without API costs |
| **Integration Tests** | Pre-deploy, weekly schedule | Validate real LLM behavior, catch prompt regressions |

**Best Practice**: Run unit tests locally before every commit. Run integration tests before deploying to production or when modifying the date resolver prompt.

## Error Handling

The tool wrapper (`app/tools/date_resolver.py`) wraps all errors:

```python
try:
    response = resolve_date(request)
    return response.model_dump(mode='json')
except Exception as exc:
    raise ToolExecutionError(f"date_resolver failed: {exc}") from exc
```

**Internal Fallback**: The core `resolve_date()` function catches LLM failures and returns:
```python
DateResolverResponse(
    start_date=None,
    end_date=None,
    resolution_type=ResolutionType.UNRESOLVED,
    needs_clarification=True,
    clarification_question="I couldn't understand the date reference...",
    matched_pattern="llm_error_fallback"
)
```

This ensures the agent always gets a valid response, even if the LLM fails.

## Performance & Cost

- **Latency**: LLM-based resolution adds ~200-500ms compared to regex patterns
- **Cost**: Each call consumes tokens (system prompt + user input + output schema)
- **Caching**: LLM responses are not cached; repeated calls for the same phrase will invoke the LLM again
- **Optimization**: Temperature is set to 0 for deterministic output, and the model uses `reasoning_effort` settings from config

## Migration from Regex-Based Resolver

The previous regex-based resolver has been replaced with an LLM-based approach. Key differences:

| Aspect | Old (Regex) | New (LLM) |
|--------|-------------|-----------|
| **Flexibility** | Fixed patterns only | Handles variations, typos, context |
| **Latency** | ~10ms | ~200-500ms |
| **Cost** | Free | LLM API cost per call |
| **Determinism** | Fully deterministic | Mostly deterministic (temperature=0) |
| **Testing** | Direct unit tests | Mock-based unit tests |
| **Extensibility** | Add regex patterns | Prompt tuning |

**Migration Notes:**
- Tool contract is stable; slot updates and UI events work unchanged
- Tests now mock the LLM instead of testing regex patterns
- Existing conversations continue to work (no schema changes to `DateResolverResponse`)

## Future Enhancements

Potential improvements:
- **Multi-locale support**: Parse dates in non-English languages
- **Numeric format parsing**: "12/25/2025", "25-12-2025" with locale disambiguation
- **Relative ranges**: "next 3 days", "the first week of March"
- **Response caching**: Cache LLM responses for identical (text, anchor, timezone) tuples
- **Fallback to regex**: Use regex as a fast path for common patterns, LLM for complex cases

## Related Documentation

- **[Tool Registry](./README.md)**: How tools are registered and invoked
- **[Discover Tickets](./discover_tickets.md)**: Ticket search tool that uses resolved dates
- **[Onboarding](./onboarding.md)**: Guide for adding new tools
- **[System Prompt](../../app/prompts/system.txt)**: Agent instructions for tool usage
