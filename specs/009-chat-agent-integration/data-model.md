# Data Model: Chat Agent Integration

**Feature**: 009-chat-agent-integration
**Date**: 2026-02-13

## Existing Entities (No Changes)

### Task (existing — `backend/app/models/task.py`)

| Field | Type | Constraints |
|-------|------|-------------|
| id | int | PK, auto-increment |
| user_id | UUID | indexed, FK-like |
| title | str | max 255, min 1, required |
| description | str | max 2000, optional |
| is_completed | bool | default False |
| priority | str | "low" / "medium" / "high", default "medium" |
| due_date | datetime | optional |
| category | str | max 100, optional |
| created_at | datetime | auto |
| updated_at | datetime | auto |

## New Entities

### Conversation

Represents a chat thread between a user and the agent. Maps to the `ThreadMetadata` interface from `chatkit.store.Store`.

| Field | Type | Constraints |
|-------|------|-------------|
| id | str (UUID) | PK |
| user_id | UUID | indexed, required |
| title | str | optional, auto-generated from first message |
| created_at | datetime | auto |
| updated_at | datetime | auto |

**Relationships**: One user has many conversations. One conversation has many messages.

### Message

Represents a single chat message (user or agent). Maps to the `ThreadItem` interface from `chatkit.store.Store`.

| Field | Type | Constraints |
|-------|------|-------------|
| id | str (UUID) | PK |
| conversation_id | str (UUID) | FK → Conversation.id, indexed |
| role | str | "user" / "assistant" |
| content | text | required |
| tool_calls | JSON | optional, stores MCP tool call records |
| created_at | datetime | auto |

**Relationships**: Many messages belong to one conversation.

## State Transitions

### Task (via MCP tools)

```
[not exists] --create_task--> [active, is_completed=False]
[active]     --complete_task--> [completed, is_completed=True]
[completed]  --update_task(is_completed=False)--> [active]
[any]        --update_task--> [updated fields]
[any]        --delete_task--> [deleted/removed]
```

### Conversation

```
[not exists] --first message--> [active]
[active]     --ongoing chat--> [active, updated_at refreshed]
```

## MCP Tool Schemas

### add_task

**Input**: `{ title: str, description?: str, priority?: "low"|"medium"|"high", due_date?: str, category?: str }`
**Output**: `{ success: true, task: TaskResponse }` or `{ success: false, error: str }`

### list_tasks

**Input**: `{ search?: str, priority?: str, category?: str, is_completed?: bool }`
**Output**: `{ success: true, tasks: TaskResponse[], total: int }`

### complete_task

**Input**: `{ task_id: int }`
**Output**: `{ success: true, task: TaskResponse }` or `{ success: false, error: str }`

### update_task

**Input**: `{ task_id: int, title?: str, description?: str, priority?: str, due_date?: str, category?: str, is_completed?: bool }`
**Output**: `{ success: true, task: TaskResponse }` or `{ success: false, error: str }`

### delete_task

**Input**: `{ task_id: int }`
**Output**: `{ success: true, message: str }` or `{ success: false, error: str }`
