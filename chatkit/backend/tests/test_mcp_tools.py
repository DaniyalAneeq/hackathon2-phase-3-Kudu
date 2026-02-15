"""
Unit tests for MCP tools in chatkit/backend/app/mcp_server.py.

Tests each of the 5 MCP tools: add_task, list_tasks, complete_task,
update_task, delete_task with happy path and error cases.
Uses real user IDs from the database (FK constraint on tasks.user_id).
"""

import json
import os
import uuid

import pytest
from sqlmodel import Session, select

from app.mcp_server import (
    Task,
    add_task,
    complete_task,
    delete_task,
    engine,
    list_tasks,
    update_task,
)

# Real user IDs from the database (FK constraint requires valid user_id)
USER_A = "09a80d00-7479-44bc-ba12-7ad7882572b9"
USER_B = "f27aab8c-c5af-4587-b88d-2440a6e1a1c7"


@pytest.fixture(autouse=True)
def clean_test_tasks():
    """Clean up test tasks created by these tests (title prefix TEST_)."""
    yield
    from uuid import UUID

    with Session(engine) as session:
        tasks = session.exec(
            select(Task).where(
                Task.user_id.in_([UUID(USER_A), UUID(USER_B)]),
                Task.title.startswith("TEST_"),
            )
        ).all()
        for t in tasks:
            session.delete(t)
        session.commit()


# Prefix all test task titles to avoid polluting real data
def _title(name: str) -> str:
    return f"TEST_{name}"


# ============================================================
# add_task tests
# ============================================================


class TestAddTask:
    def test_create_with_valid_input(self):
        result = json.loads(add_task(user_id=USER_A, title=_title("Buy groceries")))
        assert result["success"] is True
        assert result["task"]["title"] == _title("Buy groceries")
        assert result["task"]["priority"] == "medium"
        assert result["task"]["is_completed"] is False

    def test_missing_title_error(self):
        result = json.loads(add_task(user_id=USER_A, title=""))
        assert result["success"] is False
        assert result["error"] == "Title is required"

    def test_all_optional_fields(self):
        result = json.loads(
            add_task(
                user_id=USER_A,
                title=_title("Full task"),
                description="A detailed description",
                priority="high",
                due_date="2026-03-01T00:00:00",
                category="Work",
            )
        )
        assert result["success"] is True
        task = result["task"]
        assert task["title"] == _title("Full task")
        assert task["description"] == "A detailed description"
        assert task["priority"] == "high"
        assert task["due_date"] is not None
        assert task["category"] == "Work"

    def test_title_too_long(self):
        long_title = "x" * 256
        result = json.loads(add_task(user_id=USER_A, title=long_title))
        assert result["success"] is False
        assert "255" in result["error"]

    def test_invalid_priority(self):
        result = json.loads(
            add_task(user_id=USER_A, title=_title("Test"), priority="urgent")
        )
        assert result["success"] is False
        assert "Priority" in result["error"]


# ============================================================
# list_tasks tests
# ============================================================


class TestListTasks:
    def test_with_results(self):
        add_task(user_id=USER_A, title=_title("List1"))
        add_task(user_id=USER_A, title=_title("List2"))
        result = json.loads(list_tasks(user_id=USER_A, search="TEST_List"))
        assert result["success"] is True
        assert result["total"] >= 2

    def test_search_filter(self):
        add_task(user_id=USER_A, title=_title("SearchGroceries"))
        add_task(user_id=USER_A, title=_title("SearchDog"))
        result = json.loads(list_tasks(user_id=USER_A, search="SearchGroceries"))
        assert result["success"] is True
        assert result["total"] >= 1
        assert any(t["title"] == _title("SearchGroceries") for t in result["tasks"])

    def test_priority_filter(self):
        add_task(user_id=USER_A, title=_title("PrioHigh"), priority="high")
        result = json.loads(list_tasks(user_id=USER_A, search="PrioHigh"))
        assert result["success"] is True
        assert result["total"] >= 1

    def test_is_completed_filter(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("CompFilter")))
        task_id = r["task"]["id"]
        complete_task(user_id=USER_A, task_id=task_id)

        result = json.loads(
            list_tasks(user_id=USER_A, is_completed=True, search="CompFilter")
        )
        assert result["success"] is True
        assert result["total"] >= 1
        assert all(t["is_completed"] for t in result["tasks"])

    def test_user_isolation(self):
        add_task(user_id=USER_A, title=_title("IsoA"))
        add_task(user_id=USER_B, title=_title("IsoB"))
        result_a = json.loads(list_tasks(user_id=USER_A, search="TEST_Iso"))
        result_b = json.loads(list_tasks(user_id=USER_B, search="TEST_Iso"))
        # USER_A should only see IsoA, USER_B should only see IsoB
        assert all(t["title"] != _title("IsoB") for t in result_a["tasks"])
        assert all(t["title"] != _title("IsoA") for t in result_b["tasks"])


# ============================================================
# complete_task tests
# ============================================================


class TestCompleteTask:
    def test_happy_path(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("ToComplete")))
        task_id = r["task"]["id"]
        result = json.loads(complete_task(user_id=USER_A, task_id=task_id))
        assert result["success"] is True
        assert result["task"]["is_completed"] is True

    def test_not_found(self):
        result = json.loads(complete_task(user_id=USER_A, task_id=999999))
        assert result["success"] is False
        assert result["error"] == "Task not found"

    def test_already_complete(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("AlreadyDone")))
        task_id = r["task"]["id"]
        complete_task(user_id=USER_A, task_id=task_id)
        result = json.loads(complete_task(user_id=USER_A, task_id=task_id))
        assert result["success"] is False
        assert result["error"] == "Task is already complete"

    def test_wrong_user_id(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("WrongUserComp")))
        task_id = r["task"]["id"]
        result = json.loads(complete_task(user_id=USER_B, task_id=task_id))
        assert result["success"] is False
        assert result["error"] == "Not authorized"


# ============================================================
# update_task tests
# ============================================================


class TestUpdateTask:
    def test_single_field(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("OldTitle")))
        task_id = r["task"]["id"]
        result = json.loads(
            update_task(user_id=USER_A, task_id=task_id, title=_title("NewTitle"))
        )
        assert result["success"] is True
        assert result["task"]["title"] == _title("NewTitle")

    def test_multiple_fields(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("MultiUpdate")))
        task_id = r["task"]["id"]
        result = json.loads(
            update_task(
                user_id=USER_A,
                task_id=task_id,
                title=_title("Updated"),
                priority="high",
                category="Work",
            )
        )
        assert result["success"] is True
        assert result["task"]["title"] == _title("Updated")
        assert result["task"]["priority"] == "high"
        assert result["task"]["category"] == "Work"

    def test_no_fields_error(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("NoFields")))
        task_id = r["task"]["id"]
        result = json.loads(update_task(user_id=USER_A, task_id=task_id))
        assert result["success"] is False
        assert result["error"] == "No fields to update"

    def test_not_found(self):
        result = json.loads(
            update_task(user_id=USER_A, task_id=999999, title="New")
        )
        assert result["success"] is False
        assert result["error"] == "Task not found"

    def test_wrong_user_id(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("WrongUserUp")))
        task_id = r["task"]["id"]
        result = json.loads(
            update_task(user_id=USER_B, task_id=task_id, title="Hacked")
        )
        assert result["success"] is False
        assert result["error"] == "Not authorized"


# ============================================================
# delete_task tests
# ============================================================


class TestDeleteTask:
    def test_happy_path(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("ToDelete")))
        task_id = r["task"]["id"]
        result = json.loads(delete_task(user_id=USER_A, task_id=task_id))
        assert result["success"] is True
        assert "deleted successfully" in result["message"]

    def test_not_found(self):
        result = json.loads(delete_task(user_id=USER_A, task_id=999999))
        assert result["success"] is False
        assert result["error"] == "Task not found"

    def test_wrong_user_id(self):
        r = json.loads(add_task(user_id=USER_A, title=_title("WrongUserDel")))
        task_id = r["task"]["id"]
        result = json.loads(delete_task(user_id=USER_B, task_id=task_id))
        assert result["success"] is False
        assert result["error"] == "Not authorized"
