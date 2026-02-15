"""
PostgreSQL-backed ChatKit store implementing the chatkit.store.Store interface.

Replaces MemoryStore for conversation persistence across server restarts.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

_backend_dir = Path(__file__).resolve().parent.parent
load_dotenv(_backend_dir / ".env")

from sqlmodel import Field, Session, SQLModel, create_engine, select, col

from chatkit.store import NotFoundError, Store
from chatkit.types import (
    Attachment,
    AssistantMessageContent,
    AssistantMessageItem,
    InferenceOptions,
    Page,
    ThreadItem,
    ThreadMetadata,
    UserMessageItem,
    UserMessageTextContent,
)


# ---------------------------------------------------------------------------
# SQLModel models for conversations and messages
# ---------------------------------------------------------------------------


class Conversation(SQLModel, table=True):
    __tablename__ = "conversations"

    id: str = Field(primary_key=True)
    user_id: str = Field(index=True)
    title: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class Message(SQLModel, table=True):
    __tablename__ = "messages"

    id: str = Field(primary_key=True)
    conversation_id: str = Field(index=True, foreign_key="conversations.id")
    role: str = Field()
    content: str = Field()
    tool_calls: Optional[dict] = Field(default=None, sa_type=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ---------------------------------------------------------------------------
# DatabaseStore
# ---------------------------------------------------------------------------

DATABASE_URL = os.getenv("DATABASE_URL", "")


class DatabaseStore(Store[dict]):
    """Store implementation backed by PostgreSQL using SQLModel."""

    def __init__(self, database_url: str | None = None):
        self.engine = create_engine(database_url or DATABASE_URL, echo=False)

    async def load_thread(self, thread_id: str, context: dict) -> ThreadMetadata:
        with Session(self.engine) as session:
            conv = session.get(Conversation, thread_id)
            if not conv:
                raise NotFoundError(f"Thread {thread_id} not found")
            return self._conv_to_thread(conv)

    async def save_thread(self, thread: ThreadMetadata, context: dict) -> None:
        with Session(self.engine) as session:
            conv = session.get(Conversation, thread.id)
            if conv:
                conv.title = getattr(thread, "title", conv.title)
                conv.updated_at = datetime.utcnow()
            else:
                user_id = context.get("user_id", "") if context else ""
                conv = Conversation(
                    id=thread.id,
                    user_id=user_id,
                    title=getattr(thread, "title", None),
                    created_at=thread.created_at if hasattr(thread, "created_at") else datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
            session.add(conv)
            session.commit()

    async def load_threads(
        self, limit: int, after: str | None, order: str, context: dict
    ) -> Page[ThreadMetadata]:
        with Session(self.engine) as session:
            statement = select(Conversation)
            if order == "desc":
                statement = statement.order_by(col(Conversation.created_at).desc())
            else:
                statement = statement.order_by(col(Conversation.created_at).asc())

            convs = list(session.exec(statement).all())
            threads = [self._conv_to_thread(c) for c in convs]

            return self._paginate(
                threads,
                after,
                limit,
                order,
                sort_key=lambda t: t.created_at,
                cursor_key=lambda t: t.id,
            )

    async def load_thread_items(
        self, thread_id: str, after: str | None, limit: int, order: str, context: dict
    ) -> Page[ThreadItem]:
        with Session(self.engine) as session:
            statement = select(Message).where(Message.conversation_id == thread_id)
            msgs = list(session.exec(statement).all())

            items = [self._msg_to_item(m, thread_id) for m in msgs]

            return self._paginate(
                items,
                after,
                limit,
                order,
                sort_key=lambda i: i.created_at,
                cursor_key=lambda i: i.id,
            )

    async def add_thread_item(
        self, thread_id: str, item: ThreadItem, context: dict
    ) -> None:
        with Session(self.engine) as session:
            msg = Message(
                id=item.id,
                conversation_id=thread_id,
                role=self._item_type_to_role(item),
                content=self._extract_content(item),
                created_at=item.created_at if hasattr(item, "created_at") else datetime.utcnow(),
            )
            session.add(msg)
            session.commit()

    async def save_item(self, thread_id: str, item: ThreadItem, context: dict) -> None:
        with Session(self.engine) as session:
            msg = session.get(Message, item.id)
            if msg:
                msg.content = self._extract_content(item)
                msg.role = self._item_type_to_role(item)
            else:
                msg = Message(
                    id=item.id,
                    conversation_id=thread_id,
                    role=self._item_type_to_role(item),
                    content=self._extract_content(item),
                    created_at=item.created_at if hasattr(item, "created_at") else datetime.utcnow(),
                )
            session.add(msg)
            session.commit()

    async def load_item(
        self, thread_id: str, item_id: str, context: dict
    ) -> ThreadItem:
        with Session(self.engine) as session:
            msg = session.get(Message, item_id)
            if not msg or msg.conversation_id != thread_id:
                raise NotFoundError(f"Item {item_id} not found in thread {thread_id}")
            return self._msg_to_item(msg, thread_id)

    async def delete_thread(self, thread_id: str, context: dict) -> None:
        with Session(self.engine) as session:
            # Delete messages first (FK constraint)
            msgs = session.exec(
                select(Message).where(Message.conversation_id == thread_id)
            ).all()
            for msg in msgs:
                session.delete(msg)

            conv = session.get(Conversation, thread_id)
            if conv:
                session.delete(conv)
            session.commit()

    async def delete_thread_item(
        self, thread_id: str, item_id: str, context: dict
    ) -> None:
        with Session(self.engine) as session:
            msg = session.get(Message, item_id)
            if msg and msg.conversation_id == thread_id:
                session.delete(msg)
                session.commit()

    # Attachments not implemented
    async def save_attachment(self, attachment: Attachment, context: dict) -> None:
        raise NotImplementedError()

    async def load_attachment(self, attachment_id: str, context: dict) -> Attachment:
        raise NotImplementedError()

    async def delete_attachment(self, attachment_id: str, context: dict) -> None:
        raise NotImplementedError()

    # ---------------------------------------------------------------------------
    # Helpers
    # ---------------------------------------------------------------------------

    @staticmethod
    def _conv_to_thread(conv: Conversation) -> ThreadMetadata:
        return ThreadMetadata(
            id=conv.id,
            created_at=conv.created_at,
            title=conv.title,
        )

    @staticmethod
    def _msg_to_item(msg: Message, thread_id: str) -> ThreadItem:
        if msg.role == "user":
            return UserMessageItem(
                id=msg.id,
                thread_id=thread_id,
                created_at=msg.created_at,
                content=[UserMessageTextContent(text=msg.content)],
                inference_options=InferenceOptions(),
            )
        else:
            return AssistantMessageItem(
                id=msg.id,
                thread_id=thread_id,
                created_at=msg.created_at,
                content=[AssistantMessageContent(text=msg.content)],
            )

    @staticmethod
    def _item_type_to_role(item: ThreadItem) -> str:
        item_type = getattr(item, "type", "")
        if item_type == "user_message":
            return "user"
        if item_type == "assistant_message":
            return "assistant"
        return "user"

    @staticmethod
    def _extract_content(item: ThreadItem) -> str:
        if hasattr(item, "content"):
            content = item.content
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                texts = []
                for part in content:
                    if hasattr(part, "text"):
                        texts.append(part.text)
                    elif isinstance(part, dict) and "text" in part:
                        texts.append(part["text"])
                return " ".join(texts)
        return ""

    def _paginate(
        self,
        rows: list,
        after: str | None,
        limit: int,
        order: str,
        sort_key,
        cursor_key,
    ):
        sorted_rows = sorted(rows, key=sort_key, reverse=order == "desc")
        start = 0
        if after:
            for idx, row in enumerate(sorted_rows):
                if cursor_key(row) == after:
                    start = idx + 1
                    break
        data = sorted_rows[start: start + limit]
        has_more = start + limit < len(sorted_rows)
        next_after = cursor_key(data[-1]) if has_more and data else None
        return Page(data=data, has_more=has_more, after=next_after)
