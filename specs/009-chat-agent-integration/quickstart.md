# Quickstart: Chat Agent Integration

**Feature**: 009-chat-agent-integration
**Date**: 2026-02-13

## Prerequisites

- Python 3.11+ with `uv` package manager
- Node.js 18+ with `npm`
- Neon PostgreSQL database (existing)
- `OPENAI_API_KEY` environment variable set
- Existing backend and frontend running (ports 3000 and 8000)

## Environment Variables

Add to `chatkit/backend/.env`:
```
OPENAI_API_KEY=<your-key>
DATABASE_URL=<same-neon-connection-string-as-main-backend>
BETTER_AUTH_URL=http://localhost:3000
```

## Running the Services

### 1. Main Backend (port 8000)
```bash
cd backend
fastapi dev main.py
```

### 2. Chat Backend (port 8001)
```bash
cd chatkit/backend
uv run uvicorn app.main:app --port 8001
```

### 3. Frontend (port 3000)
```bash
cd frontend
npm run dev
```

## Verifying the Integration

1. Open `http://localhost:3000` and log in
2. Click the chat FAB button (bottom-right) to open the sidebar
3. Type "Show my todos" — agent should list your current tasks
4. Type "Add a todo: Test chat agent" — agent should create a task and confirm
5. Verify the new task appears in the main dashboard

## Architecture Overview

```
Browser (localhost:3000)
  ├── Next.js Frontend (ChatKit React in sidebar)
  │     ├── REST API calls → Main Backend (port 8000)
  │     └── ChatKit protocol → Chat Backend (port 8001)
  │
  ├── Main Backend (FastAPI, port 8000)
  │     └── Direct DB access (tasks CRUD, notifications)
  │
  └── Chat Backend (FastAPI + OpenAI Agents SDK, port 8001)
        ├── OpenAI ChatKit Server (agent orchestration)
        ├── MCP Server (stdio subprocess)
        │     └── SQLModel → Neon PostgreSQL (task operations)
        └── DatabaseStore → Neon PostgreSQL (conversation persistence)
```

## Key Files (to be created/modified)

| File | Purpose |
|------|---------|
| `chatkit/backend/app/server.py` | Extend agent with MCP tools and todo instructions |
| `chatkit/backend/app/mcp_server.py` | New MCP server with 5 todo tools |
| `chatkit/backend/app/db_store.py` | PostgreSQL-backed ChatKit store (replaces MemoryStore) |
| `chatkit/backend/app/auth.py` | JWT verification (reuses JWKS pattern from main backend) |
| `frontend/components/chat/ChatWrapper.tsx` | Replace stub with ChatKit React component |
| `frontend/components/chat/Chat.tsx` | ChatKit panel connected to port 8001 |
| `alembic/versions/xxx_add_conversations.py` | Migration for conversations + messages tables |
