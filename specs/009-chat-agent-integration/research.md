# Research: Chat Agent Integration

**Feature**: 009-chat-agent-integration
**Date**: 2026-02-13
**Status**: Complete

## R1: MCP Server Implementation Approach

**Decision**: Build a Python MCP server using the official MCP SDK that directly imports and reuses the existing SQLModel models and database session from `backend/app/`.

**Rationale**: The constitution mandates "Official MCP SDK" and "MCP tools represent the authoritative task API." The existing `backend/app/models/task.py` already defines `Task`, `TaskCreate`, `TaskUpdate`, `TaskResponse` with SQLModel. The MCP server can import these directly rather than calling the REST API, avoiding an HTTP hop while still respecting the MCP boundary.

**Alternatives considered**:
- MCP server calls REST API (adds latency, requires the REST backend to be running)
- MCP server with its own ORM models (duplication, drift risk)
- Merge MCP into the main FastAPI backend (violates separation; MCP SDK has its own transport)

## R2: Chat Backend Architecture

**Decision**: Keep the chatkit backend as a separate FastAPI service on port 8001. It hosts the OpenAI Agents SDK agent and connects to the MCP server via stdio transport.

**Rationale**: The chatkit uses `openai-chatkit` library which has its own `ChatKitServer` pattern. The MCP server runs as a subprocess launched by the agent service. This keeps clean separation: REST backend (8000) for traditional UI, chat backend (8001) for agent interactions.

**Alternatives considered**:
- Merge chatkit into main backend (different frameworks/patterns, `ChatKitServer` doesn't fit cleanly into the existing FastAPI router structure)
- Run MCP server as HTTP service (stdio is simpler for same-machine agent-to-MCP communication)

## R3: Conversation Persistence

**Decision**: Replace the in-memory `MemoryStore` with a PostgreSQL-backed store using the same Neon database. Create `conversations` and `messages` tables.

**Rationale**: Constitution mandates "The backend server must hold no in-memory conversational state" and "Database as the Single Source of Truth" for conversations and messages. The `MemoryStore` interface (`chatkit.store.Store`) defines the contract; we implement a `DatabaseStore` that persists to PostgreSQL.

**Alternatives considered**:
- Keep MemoryStore (violates constitution — stateless server requirement)
- Use Redis for conversations (not in approved tech stack)

## R4: Frontend Chat Integration

**Decision**: Install `@openai/chatkit-react` in the Next.js frontend and implement `ChatWrapper` as a client component rendering `ChatKitPanel` connected to the chatkit backend at port 8001.

**Rationale**: Constitution mandates "OpenAI ChatKit" for frontend. The `chatkit/frontend/` already demonstrates the pattern using `useChatKit` and `<ChatKit />` from `@openai/chatkit-react`. This needs to be replicated in the Next.js app inside the existing sidebar shell.

**Alternatives considered**:
- Embed chatkit frontend via iframe (poor UX, auth complications)
- Build custom chat UI from scratch (duplicates what ChatKit provides, violates constitution)

## R5: Authentication Flow for Chat Agent

**Decision**: The Next.js frontend sends the JWT token as part of the chatkit API request context. The chatkit backend extracts the user_id from the JWT (reusing the same JWKS verification from `backend/app/core/auth.py`) and passes it to the MCP tools as a parameter.

**Rationale**: Constitution mandates user-scoped operations. The existing backend already has JWT verification via JWKS. The chat backend needs the same logic to scope all MCP tool calls to the authenticated user.

**Alternatives considered**:
- Share session cookies (chatkit backend is on a different port, CORS complications)
- Trust frontend-provided user_id without JWT verification (security risk)

## R6: Agent Intent Detection Strategy

**Decision**: Use the OpenAI Agents SDK's built-in function calling. Define MCP tools as agent tools with clear descriptions. The LLM (gpt-4.1-mini) handles intent detection natively via tool selection.

**Rationale**: Constitution says "OpenAI Agents SDK" and "Tool invocation via MCP." The Agents SDK naturally maps user intent to tool calls through the LLM's function-calling capability. No custom NLP/regex layer is needed — the LLM is the intent detector.

**Alternatives considered**:
- Custom regex/keyword matching (brittle, poor NL understanding)
- Separate NLP classification step before agent (over-engineering, adds latency)

## R7: Destructive Action Confirmation

**Decision**: Implement confirmation as a two-turn conversation pattern. When the agent detects a delete intent, it responds with a confirmation prompt instead of calling the tool. On the next user turn, if affirmative, it executes the delete. This is handled via agent instructions, not a separate state machine.

**Rationale**: The spec requires explicit confirmation for destructive actions. The OpenAI Agents SDK maintains conversation context across turns, so the agent can naturally track the pending confirmation state through conversation history.

**Alternatives considered**:
- Server-side confirmation state machine (over-engineering for a simple yes/no flow)
- Frontend confirmation dialog (bypasses the conversational pattern required by spec)

## R8: Port and CORS Configuration

**Decision**: Chat backend runs on port 8001. Frontend CORS must allow both 8000 (REST API) and 8001 (chat API). The chatkit backend CORS config mirrors the main backend's config.

**Rationale**: Both services need to be accessible from the same Next.js frontend on port 3000.

**Alternatives considered**:
- Reverse proxy (adds infrastructure complexity for a dev/hackathon setup)
- Same port with different path prefixes (ChatKitServer doesn't easily compose with existing FastAPI router)
