"""
MCP server with Todo CRUD tools using official MCP SDK with stdio transport.

Launched as a subprocess by the chat backend agent. Each tool receives user_id
as a parameter for authorization scoping.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import UUID

from dotenv import load_dotenv

# Load env vars
_backend_dir = Path(__file__).resolve().parent.parent
load_dotenv(_backend_dir / ".env")

from mcp.server.fastmcp import FastMCP
from sqlmodel import Field, Session, SQLModel, create_engine, select

# ---------------------------------------------------------------------------
# Minimal Task model (duplicated to avoid cross-package imports)
# ---------------------------------------------------------------------------


class Task(SQLModel, table=True):
    __tablename__ = "tasks"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: UUID = Field(index=True)
    title: str = Field(max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)
    is_completed: bool = Field(default=False)
    priority: str = Field(default="medium", max_length=10)
    due_date: Optional[datetime] = Field(default=None)
    category: Optional[str] = Field(default=None, max_length=100)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# Database setup
# ---------------------------------------------------------------------------

DATABASE_URL = os.getenv("DATABASE_URL", "")
engine = create_engine(DATABASE_URL, echo=False)

# ---------------------------------------------------------------------------
# MCP Server
# ---------------------------------------------------------------------------

mcp = FastMCP("todo-mcp-server")


def _task_to_dict(task: Task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "is_completed": task.is_completed,
        "priority": task.priority,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "category": task.category,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


# ---------------------------------------------------------------------------
# Tool: add_task
# ---------------------------------------------------------------------------


@mcp.tool()
def add_task(
    user_id: str,
    title: str,
    description: str | None = None,
    priority: str = "medium",
    due_date: str | None = None,
    category: str | None = None,
) -> str:
    """Create a new task for the authenticated user.

    Args:
        user_id: Authenticated user ID (UUID string, required).
        title: Task title (1-255 chars, required).
        description: Task description (max 2000 chars, optional).
        priority: "low", "medium", or "high" (default "medium").
        due_date: ISO 8601 date string (optional).
        category: Task category (max 100 chars, optional).
    """
    # Validate title
    if not title or not title.strip():
        return json.dumps({"success": False, "error": "Title is required"})
    if len(title) > 255:
        return json.dumps({"success": False, "error": "Title must be 255 characters or less"})

    # Validate priority
    if priority not in ("low", "medium", "high"):
        return json.dumps({"success": False, "error": "Priority must be 'low', 'medium', or 'high'"})

    # Validate description length
    if description and len(description) > 2000:
        return json.dumps({"success": False, "error": "Description must be 2000 characters or less"})

    # Validate category length
    if category and len(category) > 100:
        return json.dumps({"success": False, "error": "Category must be 100 characters or less"})

    # Parse due_date
    parsed_due_date = None
    if due_date:
        try:
            parsed_due_date = datetime.fromisoformat(due_date)
        except ValueError:
            return json.dumps({"success": False, "error": "Invalid due_date format. Use ISO 8601."})

    now = datetime.utcnow()
    task = Task(
        user_id=UUID(user_id),
        title=title.strip(),
        description=description,
        priority=priority,
        due_date=parsed_due_date,
        category=category,
        is_completed=False,
        created_at=now,
        updated_at=now,
    )

    try:
        with Session(engine) as session:
            session.add(task)
            session.commit()
            session.refresh(task)
            return json.dumps({"success": True, "task": _task_to_dict(task)})
    except Exception as e:
        return json.dumps({"success": False, "error": f"Unable to connect to task service"})


# ---------------------------------------------------------------------------
# Tool: list_tasks
# ---------------------------------------------------------------------------


@mcp.tool()
def list_tasks(
    user_id: str,
    search: str | None = None,
    priority: str | None = None,
    category: str | None = None,
    is_completed: bool | None = None,
) -> str:
    """Retrieve tasks for the authenticated user with optional filtering.

    Args:
        user_id: Authenticated user ID (UUID string, required).
        search: Search in title/description (optional).
        priority: Filter by priority (optional).
        category: Filter by category (optional).
        is_completed: Filter by completion status (optional).
    """
    try:
        with Session(engine) as session:
            uid = UUID(user_id)
            statement = select(Task).where(Task.user_id == uid)

            if search:
                statement = statement.where(
                    (Task.title.contains(search)) | (Task.description.contains(search))
                )
            if priority:
                statement = statement.where(Task.priority == priority)
            if category:
                statement = statement.where(Task.category == category)
            if is_completed is not None:
                statement = statement.where(Task.is_completed == is_completed)

            tasks = session.exec(statement).all()
            return json.dumps({
                "success": True,
                "tasks": [_task_to_dict(t) for t in tasks],
                "total": len(tasks),
            })
    except Exception as e:
        return json.dumps({"success": False, "error": "Unable to connect to task service"})


# ---------------------------------------------------------------------------
# Tool: complete_task
# ---------------------------------------------------------------------------


@mcp.tool()
def complete_task(user_id: str, task_id: int) -> str:
    """Mark a task as completed.

    Args:
        user_id: Authenticated user ID (UUID string, required).
        task_id: ID of the task to complete (required).
    """
    try:
        uid = UUID(user_id)
        with Session(engine) as session:
            task = session.get(Task, task_id)
            if not task:
                return json.dumps({"success": False, "error": "Task not found"})
            if task.user_id != uid:
                return json.dumps({"success": False, "error": "Not authorized"})
            if task.is_completed:
                return json.dumps({"success": False, "error": "Task is already complete"})

            task.is_completed = True
            task.updated_at = datetime.utcnow()
            session.add(task)
            session.commit()
            session.refresh(task)
            return json.dumps({"success": True, "task": _task_to_dict(task)})
    except Exception as e:
        return json.dumps({"success": False, "error": "Unable to connect to task service"})


# ---------------------------------------------------------------------------
# Tool: update_task
# ---------------------------------------------------------------------------


@mcp.tool()
def update_task(
    user_id: str,
    task_id: int,
    title: str | None = None,
    description: str | None = None,
    priority: str | None = None,
    due_date: str | None = None,
    category: str | None = None,
    is_completed: bool | None = None,
) -> str:
    """Update one or more fields of an existing task.

    Args:
        user_id: Authenticated user ID (UUID string, required).
        task_id: ID of the task to update (required).
        title: New title (optional).
        description: New description (optional).
        priority: New priority (optional).
        due_date: New deadline ISO 8601 (optional).
        category: New category (optional).
        is_completed: New completion status (optional).
    """
    # Check if any update fields provided
    updates = {}
    if title is not None:
        if not title.strip():
            return json.dumps({"success": False, "error": "Title cannot be empty"})
        if len(title) > 255:
            return json.dumps({"success": False, "error": "Title must be 255 characters or less"})
        updates["title"] = title.strip()
    if description is not None:
        if len(description) > 2000:
            return json.dumps({"success": False, "error": "Description must be 2000 characters or less"})
        updates["description"] = description
    if priority is not None:
        if priority not in ("low", "medium", "high"):
            return json.dumps({"success": False, "error": "Priority must be 'low', 'medium', or 'high'"})
        updates["priority"] = priority
    if due_date is not None:
        try:
            updates["due_date"] = datetime.fromisoformat(due_date)
        except ValueError:
            return json.dumps({"success": False, "error": "Invalid due_date format. Use ISO 8601."})
    if category is not None:
        if len(category) > 100:
            return json.dumps({"success": False, "error": "Category must be 100 characters or less"})
        updates["category"] = category
    if is_completed is not None:
        updates["is_completed"] = is_completed

    if not updates:
        return json.dumps({"success": False, "error": "No fields to update"})

    try:
        uid = UUID(user_id)
        with Session(engine) as session:
            task = session.get(Task, task_id)
            if not task:
                return json.dumps({"success": False, "error": "Task not found"})
            if task.user_id != uid:
                return json.dumps({"success": False, "error": "Not authorized"})

            for key, value in updates.items():
                setattr(task, key, value)
            task.updated_at = datetime.utcnow()
            session.add(task)
            session.commit()
            session.refresh(task)
            return json.dumps({"success": True, "task": _task_to_dict(task)})
    except Exception as e:
        return json.dumps({"success": False, "error": "Unable to connect to task service"})


# ---------------------------------------------------------------------------
# Tool: delete_task
# ---------------------------------------------------------------------------


@mcp.tool()
def delete_task(user_id: str, task_id: int) -> str:
    """Permanently delete a task.

    Args:
        user_id: Authenticated user ID (UUID string, required).
        task_id: ID of the task to delete (required).
    """
    try:
        uid = UUID(user_id)
        with Session(engine) as session:
            task = session.get(Task, task_id)
            if not task:
                return json.dumps({"success": False, "error": "Task not found"})
            if task.user_id != uid:
                return json.dumps({"success": False, "error": "Not authorized"})

            task_title = task.title
            session.delete(task)
            session.commit()
            return json.dumps({"success": True, "message": f"Task '{task_title}' deleted successfully"})
    except Exception as e:
        return json.dumps({"success": False, "error": "Unable to connect to task service"})


# ---------------------------------------------------------------------------
# Entry point (stdio transport)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    mcp.run(transport="stdio")
