import base64
import json
import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.message import Message
from app.models.user import User
from app.repositories.message_repository import MessageRepository
from app.schemas.message import MessagePageResponse, MessageResponse
from app.services.conversation_service import ConversationService

DEFAULT_LIMIT = 50
MAX_LIMIT = 100


class MessageService:
    def __init__(self, db: Session):
        self.db = db
        self.messages = MessageRepository(db)
        self.conversations = ConversationService(db)

    def list_messages(
        self,
        user: User,
        conversation_id: uuid.UUID,
        *,
        cursor: str | None = None,
        limit: int | None = None,
    ) -> MessagePageResponse:
        self.conversations.get_conversation(user, conversation_id)

        page_size = self._normalize_limit(limit)
        after_created_at: datetime | None = None
        after_id: uuid.UUID | None = None
        if cursor:
            after_created_at, after_id = self.decode_cursor(cursor)

        rows = self.messages.list_by_conversation(
            conversation_id,
            after_created_at=after_created_at,
            after_id=after_id,
            limit=page_size + 1,
        )

        has_more = len(rows) > page_size
        page_rows = rows[:page_size]
        next_cursor = (
            self.encode_cursor(page_rows[-1]) if has_more and page_rows else None
        )

        return MessagePageResponse(
            items=[MessageResponse.model_validate(row) for row in page_rows],
            next_cursor=next_cursor,
            has_more=has_more,
        )

    @staticmethod
    def encode_cursor(message: Message) -> str:
        payload = {
            "created_at": message.created_at.isoformat(),
            "id": str(message.id),
        }
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii")

    @staticmethod
    def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
        try:
            raw = base64.urlsafe_b64decode(cursor.encode("ascii"))
            payload = json.loads(raw.decode("utf-8"))
            created_at = datetime.fromisoformat(payload["created_at"])
            message_id = uuid.UUID(payload["id"])
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise AppError("Invalid cursor", status_code=400, code="invalid_cursor") from exc
        return created_at, message_id

    @staticmethod
    def _normalize_limit(limit: int | None) -> int:
        if limit is None:
            return DEFAULT_LIMIT
        if limit < 1:
            return DEFAULT_LIMIT
        return min(limit, MAX_LIMIT)
