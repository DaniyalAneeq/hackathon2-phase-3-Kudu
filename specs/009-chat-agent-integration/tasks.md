# Tasks: Chat Agent Integration

**Input**: Design documents from `/specs/009-chat-agent-integration/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/mcp-tools.md

**Tests**: Unit tests for MCP tools included (Phase 6 of plan). E2E acceptance is manual.

**Organization**: Tasks are grouped by user story where possible. Foundational infrastructure is shared across all stories and must complete first.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Dependencies & Configuration)

**Purpose**: Install all new dependencies needed for MCP server, conversation persistence, JWT auth, and ChatKit React frontend.

- [ ] T001 [P] Add `mcp`, `sqlmodel`, `asyncpg`, `psycopg2-binary`, `python-jose[cryptography]` dependencies in `chatkit/backend/pyproject.toml` and run `uv sync`
- [ ] T002 [P] Install `@openai/chatkit-react` package in `frontend/package.json` via `npm install @openai/chatkit-react`
- [ ] T003 [P] Add environment variables (`DATABASE_URL`, `BETTER_AUTH_URL`) to `chatkit/backend/.env` following the pattern in `backend/.env`

**Checkpoint**: All dependencies installed and environment configured.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST complete before any user story can work end-to-end: JWT auth, conversation persistence, MCP server scaffold, agent wiring, and frontend chat component.

**These tasks touch different files and can be parallelized where marked [P].**

- [ ] T004 [P] Implement JWT/JWKS verification module in `chatkit/backend/app/auth.py` — reuse the same JWKS pattern from `backend/app/core/auth.py` (fetch JWKS from `{BETTER_AUTH_URL}/api/auth/jwks`, verify RS256 JWT, return `user_id` UUID from `sub` claim)
- [ ] T005 [P] Create Alembic migration for `conversations` and `messages` tables in `backend/alembic/versions/` — schema per `data-model.md` (conversations: id UUID PK, user_id UUID indexed, title, created_at, updated_at; messages: id UUID PK, conversation_id UUID FK indexed, role, content, tool_calls JSON, created_at)
- [ ] T006 Create MCP server scaffold in `chatkit/backend/app/mcp_server.py` — initialize MCP server using official MCP SDK with stdio transport, configure SQLModel database session using `DATABASE_URL`, define Task model (duplicate minimal fields from `backend/app/models/task.py` to avoid cross-package imports: id, user_id, title, description, is_completed, priority, due_date, category, created_at, updated_at)
- [ ] T007 Implement `DatabaseStore` in `chatkit/backend/app/db_store.py` — implement `chatkit.store.Store` interface backed by PostgreSQL using SQLModel. Must implement all methods: `load_thread`, `save_thread`, `load_threads`, `load_thread_items`, `add_thread_item`, `save_item`, `load_item`, `delete_thread`, `delete_thread_item`. Match `MemoryStore` pagination behavior from `chatkit/backend/app/memory_store.py`. Depends on T005 (tables must exist).
- [ ] T008 Implement `Chat.tsx` client component in `frontend/components/chat/Chat.tsx` — use `"use client"` directive, import `useChatKit` and `ChatKit` from `@openai/chatkit-react`, connect to `http://localhost:8001/chatkit`, pass JWT token from `authClient` (imported from `frontend/lib/auth-client.ts`) via request headers for authentication. Depends on T002.
- [ ] T009 Replace stub in `frontend/components/chat/ChatWrapper.tsx` — remove the commented-out `<Chat />` and empty div, render the actual `<Chat />` component from `Chat.tsx`. Depends on T008.
- [ ] T010 Integrate SidebarToggle FAB in `frontend/app/dashboard/layout.tsx` — ensure the `SidebarToggle` component from `frontend/components/SidebarToggle.tsx` is rendered in the dashboard layout so users can toggle the chat sidebar. Verify sidebar opens on the right side (already configured in `AppSidebar`). Depends on T009.

**Checkpoint**: Foundation ready — JWT auth, DB persistence, MCP scaffold, frontend chat component, and sidebar toggle all in place. User story implementation can begin.

---

## Phase 3: User Story 1 — Add a Todo via Chat (Priority: P1) + User Story 2 — List Todos via Chat (Priority: P1) — MVP

**Goal**: User can open the sidebar, type "Add todo: Buy groceries" and see it created, then type "Show my todos" and see the list. This is the minimum viable product proving the full pipeline works: Frontend → Chat Backend → Agent → MCP → Database → Response.

**Independent Test**: Type "Add todo: Test item" in chat → verify confirmation message → type "Show my todos" → verify the new item appears in the list and in the main dashboard.

### Implementation

- [ ] T011 [US1] Implement `add_task` MCP tool in `chatkit/backend/app/mcp_server.py` — accepts `user_id` (str UUID, required), `title` (str, required), `description` (str, optional), `priority` (str "low"/"medium"/"high", optional, default "medium"), `due_date` (str ISO 8601, optional), `category` (str, optional). Creates task in DB scoped to `user_id`. Returns `{ "success": true, "task": {...} }` per `contracts/mcp-tools.md`. Error: missing title → `{ "success": false, "error": "Title is required" }`. Depends on T006.
- [ ] T012 [US2] Implement `list_tasks` MCP tool in `chatkit/backend/app/mcp_server.py` — accepts `user_id` (str UUID, required), `search` (str, optional), `priority` (str, optional), `category` (str, optional), `is_completed` (bool, optional). Returns `{ "success": true, "tasks": [...], "total": N }` scoped to `user_id`. Depends on T006.
- [ ] T013 [US1] [US2] Configure agent with create and list instructions in `chatkit/backend/app/server.py` — extend the existing `StarterChatServer`: (1) replace `MemoryStore` with `DatabaseStore` from T007, (2) launch MCP server (`chatkit/backend/app/mcp_server.py`) as a subprocess via stdio, (3) register `add_task` and `list_tasks` as agent tools, (4) set agent instructions for create/list intent detection per spec's intent table (Create: "Add todo", "Create task", "New todo", "Remind me to"; List: "Show todos", "What's on my list", "List tasks"), (5) inject `user_id` from request context into all tool calls, (6) agent must ask for title if missing on create, (7) agent must confirm after successful create. Depends on T004, T007, T011, T012.
- [ ] T014 [US1] [US2] Update chat backend entry point in `chatkit/backend/app/main.py` — (1) add CORS middleware allowing `http://localhost:3000`, (2) extract JWT from `Authorization: Bearer <token>` header using `auth.py` from T004, (3) pass `user_id` in request context to `ChatKitServer`, (4) return 401 for missing/invalid JWT, (5) configure server to run on port 8001. Depends on T004, T013.

**Checkpoint**: MVP complete. User can add and list todos via the chat sidebar. Verify:
- Open sidebar → type "Add todo: Buy groceries" → see confirmation
- Type "Show my todos" → see "Buy groceries" in list
- Check main dashboard → "Buy groceries" appears there too

---

## Phase 4: User Story 3 — Complete a Todo via Chat (Priority: P2) + User Story 4 — Update a Todo via Chat (Priority: P2)

**Goal**: User can mark todos as done and update their fields (title, deadline, priority) via chat.

**Independent Test**: Create a todo, then type "Complete Buy groceries" → verify status change. Type "Rename Buy groceries to Buy organic groceries" → verify title change in dashboard.

### Implementation

- [ ] T015 [P] [US3] Implement `complete_task` MCP tool in `chatkit/backend/app/mcp_server.py` — accepts `user_id` (str UUID, required), `task_id` (int, required). Sets `is_completed=True`. Returns updated task. Errors: task not found, not authorized (user_id mismatch), already complete. Depends on T006.
- [ ] T016 [P] [US4] Implement `update_task` MCP tool in `chatkit/backend/app/mcp_server.py` — accepts `user_id` (str UUID, required), `task_id` (int, required), plus optional fields: `title`, `description`, `priority`, `due_date`, `category`, `is_completed`. Updates only provided fields. Errors: task not found, not authorized, no fields provided. Depends on T006.
- [ ] T017 [US3] [US4] Add complete and update intents to agent instructions in `chatkit/backend/app/server.py` — register `complete_task` and `update_task` as agent tools, add intent detection instructions (Complete: "Mark done", "Complete", "Finish", "Check off"; Update: "Rename", "Change", "Set deadline", "Edit"), agent must handle "not found" by suggesting similar matches (FR-008), agent must handle "already complete" gracefully. Depends on T013, T015, T016.

**Checkpoint**: Full CRUD minus delete. Verify:
- Type "Complete Buy groceries" → see confirmation, status changes in dashboard
- Type "Rename Buy groceries to Buy organic groceries" → see confirmation, title changes in dashboard
- Type "Complete nonexistent task" → agent suggests similar matches

---

## Phase 5: User Story 5 — Delete a Todo via Chat (Priority: P3)

**Goal**: User can delete todos via chat with mandatory confirmation for safety.

**Independent Test**: Type "Delete Buy groceries" → agent asks for confirmation → type "yes" → todo removed from dashboard. Also test: type "no" → deletion cancelled.

### Implementation

- [ ] T018 [US5] Implement `delete_task` MCP tool in `chatkit/backend/app/mcp_server.py` — accepts `user_id` (str UUID, required), `task_id` (int, required). Permanently deletes task. Returns `{ "success": true, "message": "Task 'Buy groceries' deleted successfully" }`. Errors: task not found, not authorized. Depends on T006.
- [ ] T019 [US5] Add delete intent with confirmation protocol to agent instructions in `chatkit/backend/app/server.py` — (1) register `delete_task` as agent tool, (2) add delete intent detection (Delete: "Delete", "Remove", "Drop"), (3) CRITICAL: agent instructions MUST require confirmation before calling `delete_task` — agent responds "Are you sure you want to delete '[title]'? This cannot be undone. Reply 'yes' to confirm." and only calls the tool on affirmative reply ("yes", "confirm", "do it"), (4) any other reply cancels: "Deletion cancelled.", (5) agent NEVER auto-deletes even for "delete all" — must list affected items and confirm. Depends on T013, T018.

**Checkpoint**: Full CRUD complete with safety. Verify:
- Type "Delete Buy groceries" → confirmation prompt
- Reply "yes" → deleted, removed from dashboard
- Test again: type "Delete X" → confirm → reply "no" → "Deletion cancelled."

---

## Phase 6: User Story 6 — Sidebar Toggle and Chat Persistence (Priority: P3)

**Goal**: Chat conversation persists when sidebar is toggled open/closed within the same browser session.

**Independent Test**: Open sidebar → send messages → close sidebar → reopen → messages still visible.

### Implementation

- [ ] T020 [US6] Verify chat persistence across sidebar toggle in `frontend/components/chat/Chat.tsx` — ensure the ChatKit component maintains state when the sidebar is hidden/shown. If `ChatKit` component unmounts on sidebar close, wrap in a persistence strategy: either (1) keep the component mounted but hidden via CSS when sidebar is closed, or (2) store conversation thread ID and reload on remount. Verify: new browser session starts fresh chat (no cross-session persistence required per spec). Depends on T009, T014.

**Checkpoint**: All user stories complete. Verify sidebar toggle preserves chat.

---

## Phase 7: Error Handling & Edge Cases

**Purpose**: Harden error handling across MCP server, agent, and frontend per spec's edge cases and error categories.

- [ ] T021 [P] Add comprehensive error handling to all MCP tools in `chatkit/backend/app/mcp_server.py` — wrap all tool implementations with try/except for database errors (connection failures, timeouts) → return `{ "success": false, "error": "Unable to connect to task service" }`. Validate all inputs: title length (1-255), description length (max 2000), priority values ("low"/"medium"/"high"), category length (max 100). Depends on T011, T012, T015, T016, T018.
- [ ] T022 [P] Add edge case handling to agent instructions in `chatkit/backend/app/server.py` — update agent system prompt to handle: (1) unrecognized input → respond with help message listing supported commands with example: "I can help you add, list, complete, update, or delete todos. Try 'Add a todo: Walk the dog'", (2) MCP tool errors → translate to user-friendly messages, never expose raw errors, (3) ambiguous todo reference → present numbered list of matches and ask user to pick, (4) long messages → process first command only, inform user: "I processed your first request. Send additional commands one at a time." Depends on T019.
- [ ] T023 [P] Add frontend error handling in `frontend/components/chat/Chat.tsx` — handle: (1) chat backend unreachable (port 8001 down) → display "Unable to connect to the chat service. Please try again." in chat panel, (2) JWT expired → prompt user to refresh login, (3) SSE stream interruption → show retry message. No blank screens or unhandled promise rejections. Depends on T008.

**Checkpoint**: All error paths handled. Verify edge cases from spec.

---

## Phase 8: Testing & Validation

**Purpose**: Unit tests for MCP tools and E2E acceptance verification for all user stories.

- [ ] T024 Write MCP tool unit tests in `chatkit/backend/tests/test_mcp_tools.py` — test each of the 5 MCP tools: (1) `add_task`: create with valid input, missing title error, all optional fields; (2) `list_tasks`: empty list, with results, search filter, priority filter, is_completed filter; (3) `complete_task`: happy path, not found, already complete, wrong user_id; (4) `update_task`: single field, multiple fields, no fields error, not found, wrong user_id; (5) `delete_task`: happy path, not found, wrong user_id. Use test database. Depends on T021.
- [ ] T025 Run E2E acceptance validation for all 6 user stories — manually verify against spec acceptance scenarios: (US1) add todo with title, add with missing title → clarification, add with deadline; (US2) list all, empty list, filter completed; (US3) complete existing, not found → suggest similar, already complete; (US4) rename, change deadline; (US5) delete → confirm yes, delete → confirm no; (US6) sidebar toggle preserves chat. Depends on all previous tasks.

**Checkpoint**: All tests pass. All acceptance scenarios verified.

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Final cleanup and quickstart validation.

- [ ] T026 Run quickstart.md validation — follow `specs/009-chat-agent-integration/quickstart.md` step-by-step on a clean environment: start all 3 services, log in, open sidebar, execute the 5 verification commands, confirm everything works. Fix any setup issues discovered.
- [ ] T027 [P] Verify CORS configuration works end-to-end — ensure both `http://localhost:8000` (REST API) and `http://localhost:8001` (chat API) are accessible from the frontend at `http://localhost:3000` without CORS errors.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — T001, T002, T003 run in parallel immediately
- **Foundational (Phase 2)**: T004, T005, T006 can start after T001. T007 depends on T005. T008 depends on T002. T009 depends on T008. T010 depends on T009.
- **US1+US2 (Phase 3)**: T011, T012 depend on T006. T013 depends on T004, T007, T011, T012. T014 depends on T004, T013.
- **US3+US4 (Phase 4)**: T015, T016 can start after T006 (parallel with Phase 3). T017 depends on T013, T015, T016.
- **US5 (Phase 5)**: T018 can start after T006. T019 depends on T013, T018.
- **US6 (Phase 6)**: T020 depends on T009, T014.
- **Error Handling (Phase 7)**: T021, T022, T023 are parallel, depend on respective implementation tasks.
- **Testing (Phase 8)**: T024 depends on T021. T025 depends on all.
- **Polish (Phase 9)**: Depends on all previous phases.

### Critical Path

```
T001 → T006 → T011/T012 → T013 → T014 → T025 (E2E)
```

### Parallel Opportunities

```
# Phase 1 — all parallel:
T001 | T002 | T003

# Phase 2 — after T001:
T004 | T005 | T006 (parallel)
T008 (after T002)

# Phase 3+4 — after T006:
T011 | T012 | T015 | T016 (all MCP tools, parallel, same file but independent functions)
T008 → T009 → T010 (frontend chain, parallel with backend)

# Phase 7 — all parallel:
T021 | T022 | T023
```

---

## FR Traceability

| FR | Covered By |
|----|-----------|
| FR-001 (sidebar) | T008, T009, T010 |
| FR-002 (NL input) | T008 |
| FR-003 (intent detection) | T013, T017, T019 |
| FR-004 (MCP only) | T006, T011, T012, T015, T016, T018 |
| FR-005 (confirmations) | T013, T017, T019 |
| FR-006 (destructive confirm) | T019 |
| FR-007 (clarifying follow-up) | T013 |
| FR-008 (similar matches) | T017, T022 |
| FR-009 (loading indicator) | T008 |
| FR-010 (MCP error display) | T021, T022, T023 |
| FR-011 (user auth scoping) | T004, T014 |
| FR-012 (chat persistence) | T007, T020 |
| FR-013 (help message) | T022 |
| FR-014 (MCP tools) | T011, T012, T015, T016, T018 |
| FR-015 (structured responses) | T011, T012, T015, T016, T018, T021 |

---

## Implementation Strategy

### MVP First (User Stories 1+2 Only)

1. Complete Phase 1: Setup (T001–T003)
2. Complete Phase 2: Foundational (T004–T010)
3. Complete Phase 3: US1+US2 (T011–T014)
4. **STOP AND VALIDATE**: Open sidebar, add a todo, list todos
5. If working → deploy/demo the MVP

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. US1+US2 → Test → MVP!
3. US3+US4 → Test → Complete + Update working
4. US5 → Test → Delete with safety working
5. US6 → Test → Persistence verified
6. Error handling + Testing → Production-ready

---

## Notes

- [P] tasks = different files or independent functions, no blocking dependencies
- All MCP tools live in the same file (`mcp_server.py`) but as independent functions — can be written in parallel
- Agent instructions live in `server.py` — these tasks are sequential within that file
- Frontend tasks are sequential (Chat.tsx → ChatWrapper.tsx → layout.tsx)
- Backend and frontend tracks can proceed in parallel after Phase 1
- Total: 27 tasks across 9 phases
- MVP scope: 14 tasks (Phase 1–3)
