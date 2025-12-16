# Adding New Tools - Developer Onboarding Guide

## Overview

This guide walks you through adding a new LangChain tool to the travel assistant system. Tools are the primary way the LLM interacts with external services, APIs, and business logic.

## What Are Tools?

Tools are LangChain-decorated functions that the LLM can invoke during conversation. They enable the AI assistant to:

- Query external APIs
- Perform calculations
- Access databases
- Execute business logic
- Return structured data to the LLM

The LLM decides **when** to call tools based on:
- User request
- Conversation context
- Tool descriptions and schemas

## Architecture Overview

```
User Message
    ↓
LangGraph Agent
    ↓
Tool Decision (LLM)
    ↓
[Tool Call] ← You implement this
    ↓
Tool Result
    ↓
LLM Response
    ↓
User
```

### Project Structure

```
backend/app/
├── tools/               # Tool implementations
│   ├── __init__.py
│   ├── registry.py      # Tool registration
│   ├── errors.py        # Shared exceptions
│   ├── date_resolver.py # Example tool
│   ├── positions.py     # Example tool
│   ├── tickets.py       # Example tool
│   └── your_tool.py     # ← Your new tool
│
├── schemas/             # Pydantic schemas
│   ├── __init__.py
│   └── tool_requests.py # Tool input/output schemas
│
├── clients/             # External API clients (optional)
│   └── your_api.py      # ← If calling external API
│
└── graph/
    └── flow.py          # LangGraph orchestration
```

## Step-by-Step Guide

### Step 1: Define Input/Output Schemas

Create Pydantic models in `backend/app/schemas/tool_requests.py`:

```python
from pydantic import BaseModel, Field
from typing import Optional

class YourToolRequest(BaseModel):
    """Input schema for your tool."""
    
    query: str = Field(..., description="The search query")
    limit: Optional[int] = Field(10, description="Max results")
    
    # Add validation if needed
    @field_validator("limit")
    @classmethod
    def _validate_limit(cls, v: int) -> int:
        if v < 1 or v > 100:
            raise ValueError("limit must be between 1 and 100")
        return v


class YourToolResponse(BaseModel):
    """Output schema for your tool."""
    
    results: List[dict]
    total_count: int
    message: str
```

**Best Practices**:
- Use clear, descriptive field names
- Add `description` to help LLM understand schema
- Validate inputs (limits, required fields, formats)
- Include optional fields with sensible defaults
- Document edge cases in docstrings

### Step 2: Implement Business Logic (Optional)

If your tool needs to call an external API or has complex logic, create a client module:

**File**: `backend/app/clients/your_api.py`

```python
from typing import List, Optional
import httpx
from app.config import Settings, get_settings
from app.schemas.tool_requests import YourToolRequest, YourToolResponse


async def call_your_api(
    request: YourToolRequest,
    settings: Optional[Settings] = None
) -> YourToolResponse:
    """
    Call external API and return structured response.
    
    Args:
        request: Tool input parameters
        settings: App configuration (injected for testing)
        
    Returns:
        Structured response with results
        
    Raises:
        RuntimeError: If API call fails
    """
    settings = settings or get_settings()
    
    # Build API request
    url = f"{settings.your_api_base_url}/endpoint"
    params = {
        "query": request.query,
        "limit": request.limit
    }
    
    # Make async HTTP request
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(
            url,
            params=params,
            headers={"Authorization": f"Bearer {settings.your_api_key}"}
        )
        
        if response.status_code != 200:
            raise RuntimeError(
                f"API error: {response.status_code} - {response.text}"
            )
        
        data = response.json()
    
    # Parse and structure response
    return YourToolResponse(
        results=data.get("items", []),
        total_count=data.get("total", 0),
        message=f"Found {len(data.get('items', []))} results"
    )
```

**Best Practices**:
- Use async for I/O operations
- Set reasonable timeouts
- Handle errors gracefully
- Return structured Pydantic models
- Accept optional `settings` for testability

### Step 3: Create Tool Wrapper

**File**: `backend/app/tools/your_tool.py`

```python
from typing import Any, Dict, Optional
from langchain_core.tools import tool

from app.clients.your_api import call_your_api  # If using client
from app.config import Settings, get_settings
from app.schemas.tool_requests import YourToolRequest
from app.tools.errors import ToolExecutionError


def _resolve_settings(settings: Optional[Settings] = None) -> Settings:
    """Helper to resolve settings (useful for testing)."""
    return settings or get_settings()


@tool("your_tool_name", return_direct=False)
async def your_tool(
    request: YourToolRequest,
    settings: Optional[Settings] = None
) -> Dict[str, Any]:
    """
    Brief description of what your tool does.
    
    The LLM sees this docstring! Make it clear and concise.
    Explain when to use this tool and what it returns.
    
    Example usage:
    - Use when user asks about X
    - Requires Y information
    - Returns Z data
    
    Args:
        request: Tool input parameters
        settings: Optional configuration override
        
    Returns:
        Dict with tool results (JSON-serializable)
    """
    settings = _resolve_settings(settings)
    
    try:
        # Call business logic
        response = await call_your_api(request, settings=settings)
        
        # Return JSON-serializable dict
        return response.model_dump(mode='json')
        
    except Exception as exc:
        # Wrap all errors for clean LLM error messages
        raise ToolExecutionError(f"your_tool_name failed: {exc}") from exc
```

**Key Points**:
- Use `@tool()` decorator with unique name
- Docstring is visible to LLM - make it helpful!
- Tool signature: `async def your_tool(request: YourModel) -> Dict`
- Always wrap exceptions in `ToolExecutionError`
- Return JSON-serializable dict (use `model_dump(mode='json')`)

### Step 4: Register Tool

**File**: `backend/app/tools/registry.py`

```python
from app.tools.date_resolver import date_resolver_tool
from app.tools.positions import resolve_positions_tool
from app.tools.tickets import discover_tickets_tool
from app.tools.your_tool import your_tool  # ← Add import


def get_tools() -> list:
    return [
        date_resolver_tool,
        discover_tickets_tool,
        resolve_positions_tool,
        your_tool,  # ← Add to list
    ]
```

**File**: `backend/app/tools/__init__.py`

```python
from app.tools.your_tool import your_tool  # ← Add import

__all__ = [
    "ToolExecutionError",
    "date_resolver_tool",
    "discover_tickets_tool",
    "get_tools",
    "resolve_positions_tool",
    "your_tool",  # ← Add to exports
]
```

### Step 5: Update System Prompt (Optional)

If your tool requires specific guidance for the LLM, update the system prompt:

**File**: `backend/app/prompts/main_system_prompt.md`

Add a section describing:
- When to use the tool
- What inputs it needs
- How to interpret outputs
- Common edge cases

Example:
```
## Your Tool

Use `your_tool` when the user asks about [specific scenario].

Required inputs:
- query: The search query extracted from user message
- limit: Number of results (default 10)

The tool returns a list of results. Present them to the user in a clear format.
If no results found, suggest alternative queries or actions.
```

### Step 6: Write Tests

#### Unit Tests

**File**: `backend/tests/test_your_tool.py`

```python
import pytest
from app.schemas.tool_requests import YourToolRequest, YourToolResponse
from app.tools import your_tool, ToolExecutionError


pytestmark = pytest.mark.asyncio


async def test_your_tool_success(monkeypatch: pytest.MonkeyPatch):
    """Test tool with successful API response."""
    import app.tools.your_tool as tool_mod
    
    # Mock the API client
    async def fake_api_call(request, settings=None):
        return YourToolResponse(
            results=[{"id": 1, "name": "Test"}],
            total_count=1,
            message="Found 1 result"
        )
    
    monkeypatch.setattr(
        tool_mod,
        "call_your_api",
        fake_api_call,
        raising=True
    )
    
    # Call tool
    result = await your_tool.ainvoke({
        "request": YourToolRequest(query="test", limit=10)
    })
    
    # Assertions
    assert "results" in result
    assert len(result["results"]) == 1
    assert result["total_count"] == 1
    assert "message" in result


async def test_your_tool_handles_errors(monkeypatch: pytest.MonkeyPatch):
    """Test tool wraps API errors properly."""
    import app.tools.your_tool as tool_mod
    
    # Mock API to raise error
    async def boom(request, settings=None):
        raise RuntimeError("API failed")
    
    monkeypatch.setattr(tool_mod, "call_your_api", boom, raising=True)
    
    # Expect ToolExecutionError
    with pytest.raises(ToolExecutionError, match=r"your_tool_name failed:"):
        await your_tool.ainvoke({
            "request": YourToolRequest(query="test")
        })


async def test_your_tool_input_validation():
    """Test input schema validation."""
    # Invalid limit should raise validation error
    with pytest.raises(ValueError, match=r"limit must be"):
        YourToolRequest(query="test", limit=1000)
```

**Run Tests**:
```bash
pytest tests/test_your_tool.py -v
```

#### Integration Tests (Optional)

**File**: `backend/tests/integration/test_your_tool_live.py`

```python
import os
import pytest
from app.tools import your_tool
from app.schemas.tool_requests import YourToolRequest


pytestmark = [pytest.mark.asyncio, pytest.mark.integration]


async def test_live_your_tool():
    """Integration test with real API (opt-in only)."""
    if os.environ.get("RUN_LIVE_TOOLS") != "1":
        pytest.skip("Set RUN_LIVE_TOOLS=1 to run")
    
    result = await your_tool.ainvoke({
        "request": YourToolRequest(query="real query", limit=5)
    })
    
    assert isinstance(result, dict)
    assert "results" in result
```

### Step 7: Configuration

Add any required environment variables:

**File**: `backend/app/config.py`

```python
class Settings(BaseSettings):
    # ... existing settings ...
    
    # Your tool settings
    your_api_base_url: str = "https://api.example.com"
    your_api_key: Optional[str] = None
```

**File**: `backend/env.example`

```bash
# Your Tool Configuration
YOUR_API_BASE_URL=https://api.example.com
YOUR_API_KEY=your_api_key_here
```

### Step 8: Documentation

Create comprehensive documentation:

**File**: `backend/docs/tools/your_tool.md`

Include:
- **Overview**: What the tool does
- **Purpose**: Why it exists
- **Tool Definition**: Input/output schemas
- **How It Works**: Technical flow
- **Usage Examples**: Conversation examples
- **API Details**: If applicable
- **Error Handling**: Common issues
- **Testing**: How to test
- **Performance**: Latency, optimization tips

See existing tool docs for reference:
- [`date_resolver.md`](./date_resolver.md)
- [`resolve_positions.md`](./resolve_positions.md)
- [`discover_tickets.md`](./discover_tickets.md)

## Tool Design Best Practices

### 1. Single Responsibility

Each tool should do **one thing well**:
- ✅ `resolve_positions`: Location name → Position ID
- ✅ `date_resolver`: Date phrase → ISO date
- ❌ `search_and_book`: Too many responsibilities

### 2. Clear Boundaries

Tools should have clean interfaces:
- **Input**: Well-defined Pydantic schema
- **Output**: Consistent structure
- **Errors**: Predictable error handling

### 3. LLM-Friendly Descriptions

Tool docstrings guide the LLM:
```python
@tool("good_tool")
async def good_tool(request: Request) -> Dict:
    """
    Find available hotel rooms in a city for specific dates.
    
    Use when user asks about accommodation or hotels.
    Requires: city name, check-in date, check-out date
    Returns: List of hotels with prices and availability
    """
```

vs

```python
@tool("bad_tool")
async def bad_tool(request: Request) -> Dict:
    """Does hotel stuff."""  # ❌ Too vague
```

### 4. Async by Default

Use async for I/O operations:
```python
# ✅ Good
async def your_tool(request):
    data = await api_client.fetch(...)
    return process(data)

# ❌ Bad (blocks event loop)
def your_tool(request):
    data = requests.get(...)  # Synchronous I/O
    return process(data)
```

### 5. Error Context

Provide helpful error messages:
```python
# ✅ Good
raise ToolExecutionError(
    f"Failed to fetch hotels: API returned 404. "
    f"City '{request.city}' not found. Try a nearby major city."
)

# ❌ Bad
raise ToolExecutionError("API error")
```

### 6. Testability

Design for testing:
- Accept optional `settings` parameter
- Extract business logic from tool wrapper
- Mock external dependencies
- Use clear input/output contracts

### 7. Graceful Degradation

Handle partial failures:
```python
results = []
errors = []

for item in requests:
    try:
        result = await process(item)
        results.append(result)
    except Exception as e:
        errors.append(str(e))
        # Continue processing other items

return {
    "results": results,
    "partial_errors": errors if errors else None
}
```

## Tool Execution Flow

### How Tools Are Called

1. **User sends message**: "I want to go to Paris tomorrow"

2. **LangGraph invokes agent**: LLM analyzes message

3. **LLM decides to call tool**:
   ```json
   {
     "tool": "date_resolver",
     "arguments": {
       "request": {
         "text": "tomorrow",
         "timezone": "Europe/Berlin"
       }
     }
   }
   ```

4. **Tool executes**: Your code runs

5. **Tool returns result**:
   ```json
   {
     "start_date": "2025-12-16",
     "resolution_type": "single_date",
     ...
   }
   ```

6. **LLM receives result**: Decides next action (call another tool or respond to user)

### Tool Node in LangGraph

Location: `backend/app/graph/flow.py`

```python
from langgraph.prebuilt import ToolNode
from app.tools.registry import get_tools

tools = get_tools()  # ← Your tool is here
tool_node = ToolNode(tools)

# Tool node is wired into the graph
graph.add_node("tools", tool_node)
graph.add_edge("agent", "tools")  # Agent → Tools
graph.add_edge("tools", "agent")  # Tools → Agent (loop)
```

## Common Patterns

### Pattern 1: API Wrapper Tool

**Use Case**: Wrap an external REST API

**Structure**:
```
schemas/tool_requests.py    → Input/output models
clients/api_client.py       → HTTP client logic
tools/api_tool.py           → Tool wrapper
```

**Example**: `resolve_positions`, `discover_tickets`

### Pattern 2: Pure Logic Tool

**Use Case**: Computation, transformation, parsing

**Structure**:
```
schemas/tool_requests.py    → Input/output models
graph/logic_module.py       → Business logic
tools/logic_tool.py         → Tool wrapper
```

**Example**: `date_resolver`

### Pattern 3: Database Query Tool

**Use Case**: Query database for information

**Structure**:
```
schemas/tool_requests.py    → Query parameters
storage/db_client.py        → Database access layer
tools/query_tool.py         → Tool wrapper
```

**Example**: (Could add) `get_booking_history`

## Debugging Tools

### Enable Debug Logging

```python
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("app.tools.your_tool")

@tool("your_tool")
async def your_tool(request):
    logger.debug(f"Tool called with: {request}")
    result = await process(request)
    logger.debug(f"Tool returning: {result}")
    return result
```

### Test Tool Directly

```python
# In Python REPL or Jupyter notebook
from app.tools import your_tool
from app.schemas.tool_requests import YourToolRequest

request = YourToolRequest(query="test")
result = await your_tool.ainvoke({"request": request})
print(result)
```

### LangGraph Event Inspection

The chat route streams events including tool calls:

```python
# In backend/app/routes/chat.py
async for event in g.astream_events(state, version="v2"):
    if event.get("event") == "on_tool_start":
        print(f"Tool started: {event.get('name')}")
        print(f"Input: {event.get('data')}")
    
    if event.get("event") == "on_tool_end":
        print(f"Tool ended: {event.get('name')}")
        print(f"Output: {event.get('data')}")
```

## Checklist

Before submitting your new tool:

- [ ] Pydantic schemas defined in `schemas/tool_requests.py`
- [ ] Business logic implemented (client or module)
- [ ] Tool wrapper created in `tools/your_tool.py`
- [ ] Tool registered in `tools/registry.py` and `__init__.py`
- [ ] Configuration added to `config.py` and `env.example`
- [ ] Unit tests written and passing
- [ ] Integration tests added (if applicable)
- [ ] Documentation created in `docs/tools/your_tool.md`
- [ ] System prompt updated (if needed)
- [ ] Error handling covers edge cases
- [ ] Tool docstring is clear and helpful for LLM
- [ ] Code follows project conventions (async, typing, etc.)

## Examples to Study

### Minimal Tool: Date Resolver

- **Pure logic**, no external API
- Synchronous
- Pattern matching and date math
- See: `tools/date_resolver.py`, `graph/date_resolver.py`

### API Tool: Resolve Positions

- External API call (location search)
- Async HTTP client
- Error handling for network issues
- See: `tools/positions.py`, `clients/positions_api.py`

### Complex Tool: Discover Tickets

- External API call (ticket search)
- Multiple parameters
- Result transformation and summary generation
- See: `tools/tickets.py`, `clients/search_api.py`

## Getting Help

**Questions?**
- Check existing tool implementations
- Review test files for usage examples
- Read tool documentation in `docs/tools/`

**Issues?**
- Enable debug logging
- Test tool in isolation
- Check tool docstring from LLM perspective
- Verify Pydantic schema validation

**Need Review?**
- Create PR with tool implementation
- Include tests and documentation
- Add example conversation showing tool usage

## Next Steps

1. **Read existing tool docs** to understand patterns
2. **Clone a similar tool** as starting point
3. **Implement incrementally**: schema → logic → wrapper → tests
4. **Test thoroughly**: unit tests, integration tests, conversation tests
5. **Document completely**: code comments, tool docs, system prompt

Happy tool building! 🛠️

