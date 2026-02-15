# Feature Specification: Chat Agent Integration

**Feature Branch**: `009-chat-agent-integration`
**Created**: 2026-02-13
**Status**: Draft
**Input**: User description: "Integrate an AI Chat Agent into the existing Todo application. The agent lives in the sidebar, interprets natural language commands, and executes all Todo operations via an MCP server."

## Purpose and Scope

The Chat Agent provides a conversational interface for managing todos. Instead of clicking buttons and filling forms, users type natural language commands in a sidebar chat panel. The agent interprets user intent, calls the appropriate MCP server tools to perform Todo CRUD operations, and returns human-readable confirmations or clarification requests.

**In Scope**:
- Sidebar-based chat UI (migrated from existing `chatkit/` implementation)
- Natural language intent detection for Todo operations
- MCP server as the sole execution layer for all Todo mutations
- Confirmation flow for destructive actions (delete, bulk operations)
- Error handling and user feedback within the chat

**Out of Scope / Non-Goals**:
- The agent does NOT directly access the database; all operations go through MCP tools
- No autonomous scheduling or background task execution by the agent
- No multi-user collaboration or shared chat sessions
- No voice input or speech-to-text
- No custom AI model training or fine-tuning
- No changes to the existing Todo data model or backend API beyond MCP tool exposure
- No offline or local-only mode for the chat agent
- The agent does not replace the existing Todo UI; both coexist

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Add a Todo via Chat (Priority: P1)

A user opens the sidebar, types "Add a todo: Buy groceries", and the agent creates the todo and confirms it was added.

**Why this priority**: Creating todos is the most common operation. If the agent can do nothing else, adding todos via chat already delivers value.

**Independent Test**: Can be fully tested by typing a create command in the chat and verifying the todo appears in the main todo list.

**Acceptance Scenarios**:

1. **Given** the sidebar is open and the user is authenticated, **When** the user types "Add todo: Buy groceries", **Then** the agent calls the MCP create-todo tool and displays "Todo 'Buy groceries' created successfully."
2. **Given** the sidebar is open, **When** the user types "Add todo" with no title, **Then** the agent responds asking for a title: "What should the todo be called?"
3. **Given** the sidebar is open, **When** the user types "Create a task to finish homework by Friday", **Then** the agent extracts the title ("Finish homework") and deadline ("Friday") and creates the todo with both fields populated.

---

### User Story 2 - List and Query Todos (Priority: P1)

A user asks "Show my todos" or "What's on my list?" and the agent retrieves and displays the current todos.

**Why this priority**: Reading todos is equally fundamental and enables users to discover what they can act on next.

**Independent Test**: Can be tested by typing a list command and verifying the response matches the current todo state.

**Acceptance Scenarios**:

1. **Given** the user has 3 todos, **When** the user types "Show my todos", **Then** the agent calls the MCP list-todos tool and displays all 3 todos with their status.
2. **Given** the user has no todos, **When** the user types "What's on my list?", **Then** the agent responds "You have no todos right now."
3. **Given** the user has 10+ todos, **When** the user types "Show completed todos", **Then** the agent filters and shows only completed items.

---

### User Story 3 - Complete a Todo via Chat (Priority: P2)

A user types "Mark 'Buy groceries' as done" and the agent marks that todo complete.

**Why this priority**: Completing todos is a core workflow action; without it, the chat agent cannot close the loop on task management.

**Independent Test**: Can be tested by completing a known todo via chat and verifying its status changes in the main UI.

**Acceptance Scenarios**:

1. **Given** a todo "Buy groceries" exists and is incomplete, **When** the user types "Complete Buy groceries", **Then** the agent calls the MCP complete-todo tool and confirms "Todo 'Buy groceries' marked as complete."
2. **Given** no todo matches the user's input, **When** the user types "Complete Buy car", **Then** the agent responds "I couldn't find a todo matching 'Buy car'. Did you mean one of these?" and lists similar todos.
3. **Given** the todo is already complete, **When** the user types "Complete Buy groceries", **Then** the agent responds "That todo is already complete."

---

### User Story 4 - Update a Todo via Chat (Priority: P2)

A user types "Rename 'Buy groceries' to 'Buy organic groceries'" or "Change the deadline of 'Finish homework' to Monday" and the agent updates the specified field.

**Why this priority**: Editing todos rounds out CRUD and lets users refine tasks without leaving the chat.

**Independent Test**: Can be tested by updating a todo attribute via chat and verifying the change in the main UI.

**Acceptance Scenarios**:

1. **Given** a todo "Buy groceries" exists, **When** the user types "Rename Buy groceries to Buy organic groceries", **Then** the agent calls the MCP update-todo tool and confirms the rename.
2. **Given** a todo "Finish homework" exists, **When** the user types "Set deadline for Finish homework to Monday", **Then** the agent updates the deadline and confirms.

---

### User Story 5 - Delete a Todo via Chat (Priority: P3)

A user types "Delete 'Buy groceries'" and the agent asks for confirmation before removing it.

**Why this priority**: Deletion is destructive and less frequent, but still necessary for complete task management.

**Independent Test**: Can be tested by deleting a todo via chat (with confirmation) and verifying it's removed from the list.

**Acceptance Scenarios**:

1. **Given** a todo "Buy groceries" exists, **When** the user types "Delete Buy groceries", **Then** the agent responds "Are you sure you want to delete 'Buy groceries'? This cannot be undone. Reply 'yes' to confirm."
2. **Given** the agent asked for deletion confirmation, **When** the user replies "yes", **Then** the agent calls the MCP delete-todo tool and confirms "Todo 'Buy groceries' deleted."
3. **Given** the agent asked for deletion confirmation, **When** the user replies "no" or anything other than "yes", **Then** the agent responds "Deletion cancelled." and the todo remains.

---

### User Story 6 - Sidebar Toggle and Chat Persistence (Priority: P3)

A user opens the sidebar, has a conversation, closes the sidebar, and reopens it to find the conversation intact within the current session.

**Why this priority**: UX polish that prevents frustration from losing context, but not essential for core functionality.

**Independent Test**: Can be tested by toggling the sidebar and verifying the chat history persists.

**Acceptance Scenarios**:

1. **Given** the user has an active chat conversation, **When** the user closes and reopens the sidebar, **Then** the previous messages are still visible.
2. **Given** the user starts a new browser session, **When** the user opens the sidebar, **Then** the chat starts fresh (no cross-session persistence required).

---

### Edge Cases

- What happens when the MCP server is unreachable? The agent displays a user-friendly error: "I'm having trouble connecting to the task service. Please try again in a moment."
- What happens when the user types gibberish or unrecognizable commands? The agent responds: "I didn't understand that. I can help you add, list, complete, update, or delete todos. Try something like 'Add a todo: Walk the dog'."
- What happens when multiple todos match a vague reference? The agent presents a numbered list of matches and asks the user to pick one.
- What happens when the user tries to perform an action on someone else's todos? The agent only operates on the authenticated user's todos; no cross-user access is permitted.
- What happens if the agent receives a very long message? The agent processes only the first meaningful command and ignores trailing content, informing the user: "I processed your first request. Send additional commands one at a time."

## Agent Responsibilities

### Intent Detection
The agent parses natural language input and maps it to one of the supported Todo operations. Supported intents:

| Intent | Example Phrases | MCP Tool |
|--------|----------------|----------|
| Create | "Add todo", "Create task", "New todo", "Remind me to" | `create-todo` |
| List   | "Show todos", "What's on my list", "List tasks" | `list-todos` |
| Complete | "Mark done", "Complete", "Finish", "Check off" | `complete-todo` |
| Update | "Rename", "Change", "Set deadline", "Edit" | `update-todo` |
| Delete | "Delete", "Remove", "Drop" | `delete-todo` |

### Validation
- The agent validates that required fields are present before calling MCP tools (e.g., a create command must have a title)
- If required information is missing, the agent asks a single targeted follow-up question
- The agent does not guess or fabricate missing data

### Confirmation Protocol
- **Non-destructive actions** (create, list, complete, update): Execute immediately and confirm
- **Destructive actions** (delete): Require explicit user confirmation before execution
- **Bulk operations** (if supported): Always require confirmation with a count summary

## MCP Server Contract

### Role and Boundaries
The MCP server is the **sole execution layer** between the chat agent and the Todo system. The agent MUST NOT bypass the MCP server to access the database, API, or any other backend service directly.

**MCP Server Responsibilities**:
- Expose Todo CRUD operations as callable tools
- Validate input parameters and return structured responses
- Enforce authorization (only operate on the authenticated user's data)
- Return consistent success/error response formats

**MCP Server Does NOT**:
- Interpret natural language (that is the agent's job)
- Make decisions about user intent
- Handle chat UI or message formatting

### Agent-MCP-Todo Separation of Concerns

```
User ↔ Chat UI (Sidebar) ↔ Agent (Intent + Validation) ↔ MCP Server (Execution) ↔ Todo Backend/DB
```

- **Chat UI**: Renders messages, captures input, displays agent responses
- **Agent**: Parses intent, validates inputs, formats responses, manages conversation state
- **MCP Server**: Executes operations, enforces data rules, returns structured results
- **Todo Backend/DB**: Source of truth for all todo data

## UX Feedback and Error Handling

### Feedback Patterns
- **Loading state**: While the agent processes a command, show a typing indicator or "Thinking..." message
- **Success**: Clear confirmation with the action taken and affected todo name
- **Partial match**: When the user's reference is ambiguous, present numbered options
- **Error**: User-friendly message explaining what went wrong and suggesting a retry or alternative
- **Unrecognized input**: Helpful response listing what the agent can do, with an example command

### Error Categories
- **Validation errors** (missing title, invalid date): Agent asks for the missing information
- **Not found errors** (todo doesn't exist): Agent suggests similar matches or asks user to rephrase
- **Service errors** (MCP unreachable, timeout): Agent displays a friendly retry message
- **Authorization errors** (not logged in): Agent prompts user to log in

## Safety Rules for Destructive Actions

1. **Delete operations** always require explicit "yes" confirmation
2. The agent NEVER auto-deletes todos, even if instructed to "delete all"
3. Bulk delete requests display the count and list of affected todos before asking for confirmation
4. Confirmation prompts clearly state the action is irreversible
5. Any response other than an affirmative ("yes", "confirm", "do it") cancels the destructive action

## Assumptions

- The existing Todo app has a working backend with CRUD capabilities that can be exposed via MCP tools
- The `chatkit/` directory contains a basic chat UI (frontend + backend) that can be adapted for sidebar integration
- The sidebar component already exists in the main application layout
- Authentication is already implemented; the agent operates within the authenticated user's session context
- The MCP server will be implemented as part of this feature (it does not exist yet)

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST display the chat agent inside the application sidebar
- **FR-002**: System MUST accept natural language input from the user in the chat panel
- **FR-003**: Agent MUST detect user intent and map it to a supported Todo operation (create, list, complete, update, delete)
- **FR-004**: Agent MUST call the appropriate MCP server tool for every Todo operation (no direct database or API access)
- **FR-005**: Agent MUST return a human-readable confirmation message after every successful operation
- **FR-006**: Agent MUST ask for confirmation before executing any destructive action (delete)
- **FR-007**: Agent MUST ask a clarifying follow-up when required input is missing (e.g., no title for a create command)
- **FR-008**: Agent MUST present a list of similar matches when the user's todo reference is ambiguous
- **FR-009**: System MUST show a loading/typing indicator while the agent processes a command
- **FR-010**: System MUST display a user-friendly error message when the MCP server is unreachable
- **FR-011**: Agent MUST only operate on the authenticated user's todos
- **FR-012**: Chat conversation history MUST persist within the current browser session (survives sidebar toggle)
- **FR-013**: Agent MUST respond with a help message listing supported commands when input is unrecognizable
- **FR-014**: MCP server MUST expose tools for create, read, complete, update, and delete Todo operations
- **FR-015**: MCP server MUST return structured success/error responses to the agent

### Key Entities

- **Chat Message**: Represents a single message in the conversation; has a sender (user or agent), content, and timestamp
- **Chat Session**: The conversation context within a browser session; contains an ordered list of messages
- **MCP Tool Call**: A structured request from the agent to the MCP server; includes tool name, parameters, and returns a result
- **Todo** (existing): The task entity managed by the Todo app; has title, status, deadline, and other attributes

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Users can create a todo via chat in under 10 seconds (from typing to confirmation)
- **SC-002**: Agent correctly interprets user intent for supported commands at least 90% of the time on first attempt
- **SC-003**: 100% of destructive actions require user confirmation before execution
- **SC-004**: Users receive a meaningful response (confirmation, clarification, or error) within 5 seconds of sending a message
- **SC-005**: All Todo operations performed via the agent produce the same result as performing them through the traditional UI
- **SC-006**: Users who have never used the agent can successfully add and complete a todo on their first attempt without external help
