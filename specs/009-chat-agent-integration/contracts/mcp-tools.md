# MCP Tool Contracts: Chat Agent Integration

**Feature**: 009-chat-agent-integration
**Date**: 2026-02-13

## Overview

All MCP tools are exposed via the official MCP SDK using stdio transport. The chat backend agent launches the MCP server as a subprocess. Every tool receives `user_id` (UUID string) as a required parameter for authorization scoping.

## Tools

### `add_task`

**Purpose**: Create a new task for the authenticated user.

**Parameters**:
| Name | Type | Required | Description |
|------|------|----------|-------------|
| user_id | string (UUID) | yes | Authenticated user ID |
| title | string | yes | Task title (1-255 chars) |
| description | string | no | Task description (max 2000 chars) |
| priority | string | no | "low", "medium", or "high" (default: "medium") |
| due_date | string (ISO 8601) | no | Task deadline |
| category | string | no | Task category (max 100 chars) |

**Returns**:
```json
{
  "success": true,
  "task": {
    "id": 1,
    "title": "Buy groceries",
    "description": null,
    "is_completed": false,
    "priority": "medium",
    "due_date": null,
    "category": null,
    "created_at": "2026-02-13T10:00:00Z",
    "updated_at": "2026-02-13T10:00:00Z"
  }
}
```

**Errors**:
- Missing title → `{ "success": false, "error": "Title is required" }`
- Title too long → `{ "success": false, "error": "Title must be 255 characters or less" }`

---

### `list_tasks`

**Purpose**: Retrieve tasks for the authenticated user with optional filtering.

**Parameters**:
| Name | Type | Required | Description |
|------|------|----------|-------------|
| user_id | string (UUID) | yes | Authenticated user ID |
| search | string | no | Search in title/description |
| priority | string | no | Filter by priority |
| category | string | no | Filter by category |
| is_completed | boolean | no | Filter by completion status |

**Returns**:
```json
{
  "success": true,
  "tasks": [ /* TaskResponse objects */ ],
  "total": 5
}
```

---

### `complete_task`

**Purpose**: Mark a task as completed.

**Parameters**:
| Name | Type | Required | Description |
|------|------|----------|-------------|
| user_id | string (UUID) | yes | Authenticated user ID |
| task_id | integer | yes | ID of the task to complete |

**Returns**:
```json
{
  "success": true,
  "task": { /* updated TaskResponse with is_completed=true */ }
}
```

**Errors**:
- Task not found → `{ "success": false, "error": "Task not found" }`
- Not authorized → `{ "success": false, "error": "Not authorized" }`
- Already complete → `{ "success": false, "error": "Task is already complete" }`

---

### `update_task`

**Purpose**: Update one or more fields of an existing task.

**Parameters**:
| Name | Type | Required | Description |
|------|------|----------|-------------|
| user_id | string (UUID) | yes | Authenticated user ID |
| task_id | integer | yes | ID of the task to update |
| title | string | no | New title |
| description | string | no | New description |
| priority | string | no | New priority |
| due_date | string (ISO 8601) | no | New deadline |
| category | string | no | New category |
| is_completed | boolean | no | New completion status |

**Returns**:
```json
{
  "success": true,
  "task": { /* updated TaskResponse */ }
}
```

**Errors**:
- Task not found → `{ "success": false, "error": "Task not found" }`
- Not authorized → `{ "success": false, "error": "Not authorized" }`
- No fields provided → `{ "success": false, "error": "No fields to update" }`

---

### `delete_task`

**Purpose**: Permanently delete a task.

**Parameters**:
| Name | Type | Required | Description |
|------|------|----------|-------------|
| user_id | string (UUID) | yes | Authenticated user ID |
| task_id | integer | yes | ID of the task to delete |

**Returns**:
```json
{
  "success": true,
  "message": "Task 'Buy groceries' deleted successfully"
}
```

**Errors**:
- Task not found → `{ "success": false, "error": "Task not found" }`
- Not authorized → `{ "success": false, "error": "Not authorized" }`

---

## Chat Backend API Contract

### `POST /chatkit`

**Purpose**: Process a chat message through the OpenAI ChatKit protocol.

**Transport**: OpenAI ChatKit wire protocol (handled by `chatkit.server.ChatKitServer`).

**Authentication**: JWT Bearer token passed via request headers. The chat backend extracts `user_id` from the JWT and injects it into MCP tool calls.

**Response**: Server-Sent Events (SSE) stream containing agent response and tool call records.

**Error Responses**:
- 401 Unauthorized → Invalid or missing JWT
- 500 Internal Server Error → Agent/MCP failure (agent returns user-friendly error message in stream)
