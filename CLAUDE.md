# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Agentic travel assistant chatbot with a Python backend (FastAPI + LangGraph) and Next.js frontend. The agent handles travel queries, resolves locations, searches tickets via external APIs, and supports booking flows. Checkpoints are persisted in Couchbase; optional tracing via Langfuse.

## Common Commands

### Backend

```bash
cd backend

# Install dependencies (editable mode)
pip install -e .
pip install -e ".[dev]"   # with dev tools (pytest, ruff, mypy)

# Run server locally
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Run all tests
pytest

# Run specific test file
pytest tests/test_conversation_management.py -v

# Run single test
pytest tests/test_conversation_management.py::test_list_conversations_filtered_by_user_id -v

# Lint
ruff check .

# Type check
mypy app/
```

### Frontend

```bash
cd frontend

npm install
npm run dev -- --port 3030   # dev server
npm run build                 # production build
npm run lint                  # lint check
```

### Docker (Full Stack)

```bash
# From repo root
docker-compose up --build   # API at :8000, Couchbase UI at :8091
docker-compose down
```

## Architecture

### Backend (`backend/`)

- **`app/main.py`** - FastAPI app factory with CORS and route registration
- **`app/config.py`** - Pydantic settings from environment variables
- **`app/routes/chat.py`** - Chat endpoints: `/chat/stream` (SSE), `/chat/history/{id}`, `/chat/conversations`
- **`app/routes/booked_tickets.py`** - Booked tickets management endpoints
- **`app/graph/flow.py`** - LangGraph agent definition with tool routing (agent → tools → agent loop)
- **`app/graph/state.py`** - Graph state types: `SlotState`, `ConversationMetadata`
- **`app/tools/`** - LangChain tools: `date_resolver.py`, `tickets.py`, `positions.py`
- **`app/clients/`** - HTTP clients for external APIs (ticket search, position resolver)
- **`app/storage/couchbase.py`** - Couchbase checkpoint storage with user scoping and N1QL queries
- **`app/instrumentation/langfuse.py`** - Optional Langfuse tracing hook
- **`app/prompts/`** - System prompt management

### Frontend (`frontend/`)

- **`app/page.tsx`** - Main chat page with conversation UI
- **`app/layout.tsx`** - Root layout
- **`lib/api.ts`** - API client with SSE streaming, user ID management
- **`lib/state.ts`** - Global state management
- **`components/`** - React components (chat window, ticket cards, sidebar)

### Data Flow

1. User sends message → `POST /chat/stream` with SSE
2. Backend invokes LangGraph agent with conversation state
3. Agent may call tools (date resolver, ticket search, position lookup)
4. Tool results fed back to agent for response generation
5. Streaming response sent via SSE events
6. State checkpointed to Couchbase

### Key Patterns

- **Conversation scoping**: All endpoints accept `user_id` for per-user isolation
- **URL-based navigation**: Frontend tracks active conversation via `?c={conversation_id}` query param
- **Stream isolation**: AbortController + stream token guards prevent cross-conversation data leaks
- **Tool routing**: LangGraph conditional edges route between agent and tools until final response

## Environment Variables

Backend expects `backend/.env`:
```
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4o
COUCHBASE_CONNECTION_STRING=couchbase://localhost
COUCHBASE_USERNAME=admin
COUCHBASE_PASSWORD=password
COUCHBASE_BUCKET=travel_chat
TICKET_API_BASE_URL=...
POSITION_API_BASE_URL=...
```

Frontend uses `NEXT_PUBLIC_API_BASE_URL` (defaults to http://localhost:8000).

## Testing Notes

- Backend tests use `FakeStore` and `FakeGraph` fixtures from `tests/conftest.py` to mock Couchbase and LangGraph
- Integration tests marked with `@pytest.mark.integration` require running services
- Frontend testing is manual (see `TESTING.md` for test cases)
