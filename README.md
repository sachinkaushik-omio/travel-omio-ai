# Travel Agentic Chatbot (LangGraph + FastAPI + Next.js)

Agentic travel assistant that answers travel queries, resolves locations, searches tickets, and supports booking flow. Backend in Python (FastAPI + LangGraph), frontend in Next.js. Checkpoints in Couchbase; tracing via Langfuse (optional).

## Stack
- Backend: FastAPI, LangGraph, LangChain OpenAI, Couchbase, SSE
- Frontend: Next.js 14, React, Tailwind
- Infra: Docker Compose (API + Couchbase)
- Tracing: Langfuse (optional)

## Prerequisites
- Python 3.11+, Node 18+, Docker/Docker Compose
- OpenAI API key (or Azure OpenAI equivalent)
- Ticket/position API base URLs + keys

## Quick Start

### Run Everything with Docker Compose

```bash
docker-compose up --build
```

This starts all services automatically:

| Service | URL | Description |
|---------|-----|-------------|
| Frontend | http://localhost:3030 | Next.js chat UI |
| API | http://localhost:8000 | FastAPI backend |
| Couchbase UI | http://localhost:8091 | Database admin (admin/password) |

The `couchbase-init` service automatically initializes the cluster, creates the bucket, and sets up indexes.

### Alternative: Run Frontend Locally (Faster Hot Reload)

```bash
# Terminal 1 - Backend services
docker-compose up couchbase couchbase-init api

# Terminal 2 - Frontend
cd frontend
npm install
npm run dev -- --port 3030
```

## Environment

Create `backend/.env`:
```env
ENVIRONMENT=dev
API_HOST=0.0.0.0
API_PORT=8000
ALLOWED_ORIGINS=http://localhost:3030

OPENAI_API_KEY=...your key...
OPENAI_MODEL=gpt-4o
OPENAI_REASONING_EFFORT=none

COUCHBASE_CONNECTION_STRING=couchbase://localhost
COUCHBASE_USERNAME=admin
COUCHBASE_PASSWORD=password
COUCHBASE_BUCKET=travel_chat

LANGFUSE_HOST=https://cloud.langfuse.com
LANGFUSE_PUBLIC_KEY=...optional...
LANGFUSE_SECRET_KEY=...optional...

OMIO_BASE_URL=https://api.omio.com/v2
DISCOVERY_API_KEY=...your key...
POSITIONS_SERVICE_URL=...your resolver api...
```

Notes:
- `ALLOWED_ORIGINS` accepts single URL, comma-separated, or JSON array (e.g., `["http://localhost:3030"]`).
- `OPENAI_REASONING_EFFORT` controls reasoning for models like gpt-5.x. Set to `none` for faster/cheaper responses.

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Frontend  │────▶│     API     │────▶│  Couchbase  │
│  (Next.js)  │     │  (FastAPI)  │     │             │
└─────────────┘     └─────────────┘     └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │  LangGraph  │
                    │   Agent     │
                    └─────────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌──────────┐
        │  Ticket  │ │ Position │ │   Date   │
        │  Search  │ │ Resolver │ │ Resolver │
        └──────────┘ └──────────┘ └──────────┘
```

## Run backend locally (no Docker)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e .

# Start Couchbase separately
docker-compose up -d couchbase couchbase-init

uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Run frontend

```bash
cd frontend
npm install
npm run dev -- --port 3030
```

Ensure `NEXT_PUBLIC_API_BASE_URL` is set in `frontend/.env.local` if your API origin differs (defaults to http://localhost:8000 in code).

## Key Endpoints
- `GET /health` — health check
- `POST /chat/stream` — SSE chat turn; body includes `content`, optional `conversation_id`, `user_id`
- `GET /chat/history/{conversation_id}` — fetch saved checkpoint/messages
- `GET /chat/conversations` — list user's conversations
- `PATCH /chat/conversations/{id}` — rename conversation
- `DELETE /chat/conversations/{id}` — delete conversation

Booking is handled via per-option `booking_link` returned by `discover_tickets` (click-through).

**Conversation Management:**
- Conversations are scoped per-user using anonymous `user_id` (stored in browser localStorage)
- Active conversation tracked via URL query param `?c={conversation_id}`
- Full conversation history persisted in Couchbase
- Stream isolation prevents cross-conversation data leaks
- See [Backend Docs](backend/docs/conversation-management.md) and [Frontend Docs](frontend/docs/conversation-management.md) for details

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app
│   │   ├── config.py            # Settings
│   │   ├── routes/chat.py       # Chat endpoints
│   │   ├── graph/flow.py        # LangGraph agent
│   │   ├── storage/couchbase.py # Database layer
│   │   └── tools/               # Agent tools
│   ├── scripts/
│   │   └── init_couchbase.py    # DB initialization
│   └── tests/
├── frontend/
│   ├── app/                     # Next.js pages
│   ├── components/              # React components
│   └── lib/                     # API client, state
├── docker-compose.yml
└── README.md
```

## Tooling & Notes
- LangGraph graph defined in `backend/app/graph/flow.py`; tools in `backend/app/graph/tools.py`.
- Checkpoints stored via `CouchbaseStore` in `backend/app/storage/couchbase.py`.
- Tracing hook in `backend/app/instrumentation/langfuse.py` (keys optional).
- Frontend chat UI at `frontend/app/page.tsx`; streaming handled in `frontend/lib/api.ts`.
- **Markdown rendering**: Assistant messages support rich formatting (bold, lists, links, code). See [frontend/docs/markdown-rendering.md](frontend/docs/markdown-rendering.md) for details on supported syntax, styling, and security.
- **Search cards**: Ticket results are displayed as persistent cards anchored to their triggering messages. See [frontend/docs/search-cards.md](frontend/docs/search-cards.md) for architecture, lifecycle, and persistence details.

## Testing

```bash
# Backend unit tests
cd backend && pytest

# Backend integration tests (requires Couchbase)
cd backend && pytest tests/integration/ -m integration
```

## Troubleshooting
- CORS: update `ALLOWED_ORIGINS` in `backend/.env`.
- Langfuse optional: leave keys empty to disable.
- Couchbase connection issues: ensure cluster is initialized via `couchbase-init` service or run `python scripts/init_couchbase.py` manually.
