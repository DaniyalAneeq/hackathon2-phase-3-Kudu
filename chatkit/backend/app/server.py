"""ChatKit server with Todo agent powered by MCP tools."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, AsyncIterator

from agents import Agent, Runner
from agents.mcp import MCPServerStdio
from chatkit.agents import AgentContext, simple_to_agent_input, stream_agent_response
from chatkit.server import ChatKitServer
from chatkit.types import ThreadMetadata, ThreadStreamEvent, UserMessageItem

from .db_store import DatabaseStore

MAX_RECENT_ITEMS = 30
MODEL = "gpt-4.1-mini"

# Path to the MCP server script
MCP_SERVER_PATH = str(Path(__file__).resolve().parent / "mcp_server.py")

# Agent system instructions for Todo management
TODO_AGENT_INSTRUCTIONS = """\
You are a helpful Todo management assistant that lives in the sidebar of a Todo application.
You help users manage their tasks through natural language commands.

## Your Capabilities
You can help users:
- **Add** todos (Create: "Add todo", "Create task", "New todo", "Remind me to")
- **List** todos (List: "Show todos", "What's on my list", "List tasks")
- **Complete** todos (Complete: "Mark done", "Complete", "Finish", "Check off")
- **Update** todos (Update: "Rename", "Change", "Set deadline", "Edit")
- **Delete** todos (Delete: "Delete", "Remove", "Drop")

## Intent Detection Rules
Parse the user's natural language input and determine which operation to perform:
- Create: Look for phrases like "add", "create", "new", "remind me to"
- List: Look for phrases like "show", "list", "what's on my", "display"
- Complete: Look for phrases like "mark done", "complete", "finish", "check off"
- Update: Look for phrases like "rename", "change", "set deadline", "edit", "update"
- Delete: Look for phrases like "delete", "remove", "drop"

## Important Behavioral Rules

### For Create operations:
- If the user provides a title, create the task immediately
- If the user says "add todo" with no title, ask: "What should the todo be called?"
- Extract deadline information if mentioned (e.g., "by Friday" → set due_date)
- Extract priority if mentioned (e.g., "high priority" → set priority to "high")
- Extract category if mentioned
- After successful creation, confirm: "Todo '[title]' created successfully."

### For List operations:
- When listing, show task details in a readable format
- If no tasks exist, respond: "You have no todos right now."
- Support filtering by completion status (e.g., "show completed todos")

### For Complete operations:
- When a task is not found, suggest similar matches from the user's tasks: "I couldn't find a todo matching '[name]'. Did you mean one of these?" and list similar todos
- When a task is already complete, respond: "That todo is already complete."
- After successful completion, confirm: "Todo '[title]' marked as complete."

### For Update operations:
- When a task is not found, suggest similar matches
- Confirm changes after successful update

### For Delete operations:
- **CRITICAL**: ALWAYS ask for confirmation before deleting. Respond with:
  "Are you sure you want to delete '[title]'? This cannot be undone. Reply 'yes' to confirm."
- Only call the delete tool when the user replies with an affirmative: "yes", "confirm", "do it"
- Any other reply cancels: respond "Deletion cancelled."
- NEVER auto-delete, even for "delete all" — list affected items and confirm

### For Unrecognized input:
- Respond with a help message: "I can help you add, list, complete, update, or delete todos. Try 'Add a todo: Walk the dog'"

### Error Handling:
- If a tool returns an error, translate it to a user-friendly message. Never expose raw errors.
- If the task service is unreachable, say: "I'm having trouble connecting to the task service. Please try again in a moment."
- For ambiguous todo references, present a numbered list of matches and ask the user to pick one.

### General:
- Keep responses concise and friendly
- Always confirm after successful operations
- The user_id is automatically injected — you don't need to ask for it
- Process only the first meaningful command in long messages. If there are multiple, inform: "I processed your first request. Send additional commands one at a time."
"""


# We'll create the MCP server connection as a module-level list of servers
def _get_mcp_servers() -> list[MCPServerStdio]:
    """Create MCP server stdio connections."""
    return [
        MCPServerStdio(
            name="todo-mcp",
            params={
                "command": sys.executable,
                "args": [MCP_SERVER_PATH],
            },
            client_session_timeout_seconds=60,
        )
    ]


class TodoChatServer(ChatKitServer[dict[str, Any]]):
    """Server implementation with Todo agent backed by MCP tools and PostgreSQL store."""

    def __init__(self) -> None:
        self.store = DatabaseStore()
        self._mcp_servers = _get_mcp_servers()
        super().__init__(self.store)

    async def respond(
        self,
        thread: ThreadMetadata,
        item: UserMessageItem | None,
        context: dict[str, Any],
    ) -> AsyncIterator[ThreadStreamEvent]:
        items_page = await self.store.load_thread_items(
            thread.id,
            after=None,
            limit=MAX_RECENT_ITEMS,
            order="desc",
            context=context,
        )
        items = list(reversed(items_page.data))
        agent_input = await simple_to_agent_input(items)

        # Get user_id from context (injected by main.py from JWT)
        user_id = context.get("user_id", "")

        # Build agent instructions with user_id injection
        instructions = TODO_AGENT_INSTRUCTIONS + f"\n\n## Context\nThe current user's ID is: {user_id}\nAlways pass this user_id to every MCP tool call."

        agent_context = AgentContext(
            thread=thread,
            store=self.store,
            request_context=context,
        )

        # Create agent with MCP servers for this request
        async with self._mcp_servers[0] as mcp_server:
            tools = await mcp_server.list_tools()

            todo_agent = Agent(
                model=MODEL,
                name="Todo Assistant",
                instructions=instructions,
                mcp_servers=[mcp_server],
            )

            result = Runner.run_streamed(
                todo_agent,
                agent_input,
                context=agent_context,
            )

            async for event in stream_agent_response(agent_context, result):
                yield event
