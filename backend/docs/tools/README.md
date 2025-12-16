# Tools Documentation

This directory contains comprehensive documentation for all LangChain/LangGraph tools used in the travel assistant system.

## What Are Tools?

Tools are LangChain-decorated functions that enable the AI assistant to interact with external services, APIs, and business logic. The LLM autonomously decides when to invoke tools based on conversation context and user needs.

## Available Tools

### Core Search Tools

| Tool | Purpose | Documentation |
|------|---------|---------------|
| **`discover_tickets`** | Search for transportation tickets (bus/train/flight) between locations | [📄 discover_tickets.md](./discover_tickets.md) |
| **`resolve_positions`** | Convert location names to backend position IDs | [📄 resolve_positions.md](./resolve_positions.md) |
| **`date_resolver`** | Parse relative date phrases into concrete ISO dates | [📄 date_resolver.md](./date_resolver.md) |

## Tool Execution Flow

```
User: "I want to go from Berlin to Paris tomorrow"
  ↓
LLM: Extracts entities (Berlin, Paris, tomorrow)
  ↓
Tool Calls:
  1. resolve_positions(origin="Berlin", destination="Paris")
     → Returns position IDs
  
  2. date_resolver(text="tomorrow")
     → Returns "2025-12-16"
  
  3. discover_tickets(origin_id="...", destination_id="...", date="2025-12-16")
     → Returns available tickets
  ↓
LLM: Formats results as user-friendly response
  ↓
User: Sees ticket options with prices
```

## Documentation Structure

Each tool has comprehensive documentation covering:

- **Overview**: What the tool does and why it exists
- **Purpose**: Problem it solves
- **Tool Definition**: Input/output schemas with examples
- **How It Works**: Technical implementation details
- **Usage Examples**: Real conversation flows
- **API Details**: External service integration (if applicable)
- **Testing**: Unit and integration test strategies
- **Error Handling**: Common issues and solutions
- **Performance**: Latency, optimization tips
- **Future Enhancements**: Planned improvements

## Adding New Tools

Want to add a new tool to the system? Start here:

**📚 [Onboarding Guide](./onboarding.md)** - Complete guide for implementing new tools

The onboarding guide covers:
- Step-by-step implementation process
- Architecture and design patterns
- Code examples and templates
- Testing strategies
- Best practices and common pitfalls
- Integration checklist

## Quick Reference

### Tool Implementation Locations

```
backend/app/
├── tools/                  # Tool wrappers (LangChain @tool decorators)
│   ├── date_resolver.py
│   ├── positions.py
│   ├── tickets.py
│   ├── registry.py         # Tool registration
│   └── errors.py           # Shared exceptions
│
├── schemas/                # Pydantic input/output schemas
│   └── tool_requests.py
│
├── clients/                # External API clients
│   ├── positions_api.py
│   └── search_api.py
│
└── graph/
    ├── flow.py             # LangGraph orchestration
    └── date_resolver.py    # Business logic (date parsing)
```

### Tool Workflow

1. **Define Schemas** (`schemas/tool_requests.py`)
   - Create Pydantic models for input/output
   - Add validation and defaults

2. **Implement Logic** (`clients/` or `graph/`)
   - Business logic or API client
   - Async for I/O operations
   - Error handling

3. **Create Tool Wrapper** (`tools/your_tool.py`)
   - `@tool` decorator with clear name
   - Helpful docstring (LLM sees this!)
   - Error wrapping

4. **Register Tool** (`tools/registry.py`)
   - Add to `get_tools()` function
   - Export from `__init__.py`

5. **Write Tests** (`tests/test_your_tool.py`)
   - Unit tests with mocks
   - Integration tests (optional)

6. **Document** (`docs/tools/your_tool.md`)
   - Comprehensive documentation
   - Examples and troubleshooting

## Testing Tools

### Run All Tool Tests
```bash
cd backend
pytest tests/test_tools.py -v
```

### Run Specific Tool Tests
```bash
pytest tests/test_tools.py::test_date_resolver_tool_success -v
```

### Run Integration Tests
```bash
export RUN_LIVE_TOOLS=1
export POSITIONS_SERVICE_URL=https://api.omio.com/nemo/positions
export DISCOVERY_API_KEY=your_key
pytest tests/integration/test_tools_live.py -v
```

## Configuration

Tools are configured via environment variables:

```bash
# Positions Service
POSITIONS_SERVICE_URL=https://api.omio.com/nemo/positions

# Discovery API (Tickets)
OMIO_BASE_URL=https://api.omio.com
DISCOVERY_API_KEY=your_api_key_here

# LLM Configuration
OPENAI_API_KEY=your_openai_key
OPENAI_MODEL=gpt-4
```

See `backend/env.example` for complete configuration reference.

## Tool Design Principles

### 1. Single Responsibility
Each tool does one thing well. Don't create mega-tools that do everything.

### 2. Clear Interfaces
- Well-defined Pydantic input schemas
- Consistent output format
- Predictable error handling

### 3. LLM-Friendly
- Tool names describe purpose clearly
- Docstrings guide when to use tool
- Output is structured and actionable

### 4. Testable
- Accept optional `settings` for dependency injection
- Mock external APIs in tests
- Clear input/output contracts

### 5. Async by Default
Use `async`/`await` for I/O operations to avoid blocking the event loop.

### 6. Graceful Errors
- Wrap exceptions in `ToolExecutionError`
- Provide context in error messages
- Allow LLM to retry or ask for clarification

## Common Patterns

### Pattern 1: API Wrapper
Tool wraps an external REST API.

**Example**: `resolve_positions`, `discover_tickets`

**Structure**:
- Schema in `schemas/tool_requests.py`
- HTTP client in `clients/api_client.py`
- Tool wrapper in `tools/api_tool.py`

### Pattern 2: Pure Logic
Tool performs computation without external calls.

**Example**: `date_resolver`

**Structure**:
- Schema in `schemas/tool_requests.py`
- Business logic in `graph/logic_module.py`
- Tool wrapper in `tools/logic_tool.py`

### Pattern 3: Database Query
Tool queries application database.

**Example**: (Could add) `get_booking_history`

**Structure**:
- Schema in `schemas/tool_requests.py`
- DB client in `storage/db_client.py`
- Tool wrapper in `tools/query_tool.py`

## Debugging

### Enable Debug Logging
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Test Tool Directly
```python
from app.tools import your_tool
result = await your_tool.ainvoke({"request": {...}})
```

### Inspect LangGraph Events
Tool calls and results are logged in the streaming chat endpoint. Check `backend/app/routes/chat.py` for event inspection.

## Related Documentation

- **[Parent Docs](../README.md)**: Main documentation index
- **[Discover Tickets](../discover_tickets.md)**: Original detailed API documentation
- **[Date Resolver](../date_resolver.md)**: Date parsing implementation details

## Contributing

When adding or modifying tools:

1. Update relevant documentation
2. Add/update tests
3. Update this README if adding new tools
4. Update system prompt if LLM guidance needed
5. Run all tests before submitting PR

## Questions?

- Check individual tool documentation
- Review onboarding guide for implementation patterns
- Study existing tool implementations
- Run tests to understand expected behavior

---

**Last Updated**: December 2025

