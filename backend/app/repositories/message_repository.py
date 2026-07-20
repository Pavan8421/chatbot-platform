import uuid
from datetime import datetime

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models.message import Message


class MessageRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_by_conversation(
        self,
        conversation_id: uuid.UUID,
        *,
        after_created_at: datetime | None = None,
        after_id: uuid.UUID | None = None,
        limit: int,
    ) -> list[Message]:
        query = self.db.query(Message).filter(Message.conversation_id == conversation_id)

        if after_created_at is not None and after_id is not None:
            query = query.filter(
                or_(
                    Message.created_at > after_created_at,
                    and_(
                        Message.created_at == after_created_at,
                        Message.id > after_id,
                    ),
                )
            )

        return (
            query.order_by(Message.created_at.asc(), Message.id.asc())
            .limit(limit)
            .all()
        )

    def list_recent(self, conversation_id: uuid.UUID, *, limit: int) -> list[Message]:
        """Newest-first fetch, returned oldest→newest for LLM context."""
        if limit <= 0:
            return []

        rows = (
            self.db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
            .all()
        )
        rows.reverse()
        return rows

    def create(
        self,
        *,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        token_usage: int | None = None,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            token_usage=token_usage,
        )
        self.db.add(message)
        self.db.flush()
        self.db.refresh(message)
        return message
