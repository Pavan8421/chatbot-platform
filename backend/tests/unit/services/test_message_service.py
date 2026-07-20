import base64
import json
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import AppError, NotFoundError
from app.models.message import Message
from app.models.user import User
from app.services.message_service import DEFAULT_LIMIT, MAX_LIMIT, MessageService


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def message_service(db):
    service = MessageService(db)
    service.messages = MagicMock()
    service.conversations = MagicMock()
    return service


def _make_user() -> User:
    return User(
        id=uuid.uuid4(),
        name="Test User",
        email="test@example.com",
        password_hash="hash",
    )


def _make_message(
    *,
    conversation_id: uuid.UUID | None = None,
    created_at: datetime | None = None,
    role: str = "user",
    content: str = "hello",
) -> Message:
    message = Message(
        id=uuid.uuid4(),
        conversation_id=conversation_id or uuid.uuid4(),
        role=role,
        content=content,
        token_usage=None,
    )
    message.created_at = created_at or datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    return message


class TestCursorCodec:
    def test_encode_decode_round_trip(self):
        message = _make_message()
        cursor = MessageService.encode_cursor(message)
        created_at, message_id = MessageService.decode_cursor(cursor)

        assert message_id == message.id
        assert created_at == message.created_at

    def test_decode_rejects_invalid_base64(self):
        with pytest.raises(AppError, match="Invalid cursor") as exc_info:
            MessageService.decode_cursor("not-a-cursor!!!")
        assert exc_info.value.status_code == 400
        assert exc_info.value.code == "invalid_cursor"

    def test_decode_rejects_missing_fields(self):
        raw = base64.urlsafe_b64encode(json.dumps({"id": str(uuid.uuid4())}).encode()).decode()
        with pytest.raises(AppError, match="Invalid cursor"):
            MessageService.decode_cursor(raw)

    def test_decode_rejects_bad_uuid(self):
        payload = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "id": "not-a-uuid",
        }
        raw = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
        with pytest.raises(AppError, match="Invalid cursor"):
            MessageService.decode_cursor(raw)


class TestNormalizeLimit:
    def test_default_when_none(self):
        assert MessageService._normalize_limit(None) == DEFAULT_LIMIT

    def test_default_when_below_one(self):
        assert MessageService._normalize_limit(0) == DEFAULT_LIMIT
        assert MessageService._normalize_limit(-5) == DEFAULT_LIMIT

    def test_caps_at_max(self):
        assert MessageService._normalize_limit(1000) == MAX_LIMIT

    def test_keeps_valid_value(self):
        assert MessageService._normalize_limit(25) == 25


class TestListMessages:
    def test_empty_page(self, message_service):
        user = _make_user()
        conversation_id = uuid.uuid4()
        message_service.messages.list_by_conversation.return_value = []

        page = message_service.list_messages(user, conversation_id)

        assert page.items == []
        assert page.next_cursor is None
        assert page.has_more is False
        message_service.conversations.get_conversation.assert_called_once_with(
            user,
            conversation_id,
        )
        message_service.messages.list_by_conversation.assert_called_once_with(
            conversation_id,
            after_created_at=None,
            after_id=None,
            limit=DEFAULT_LIMIT + 1,
        )

    def test_page_with_has_more(self, message_service):
        user = _make_user()
        conversation_id = uuid.uuid4()
        rows = [
            _make_message(
                conversation_id=conversation_id,
                content=f"msg-{i}",
                created_at=datetime(2026, 1, 1, 12, i, 0, tzinfo=timezone.utc),
            )
            for i in range(3)
        ]
        message_service.messages.list_by_conversation.return_value = rows

        page = message_service.list_messages(user, conversation_id, limit=2)

        assert len(page.items) == 2
        assert page.has_more is True
        assert page.next_cursor == MessageService.encode_cursor(rows[1])
        assert page.items[0].content == "msg-0"
        assert page.items[1].content == "msg-1"

    def test_exact_page_has_no_more(self, message_service):
        user = _make_user()
        conversation_id = uuid.uuid4()
        rows = [
            _make_message(conversation_id=conversation_id, content="only"),
        ]
        message_service.messages.list_by_conversation.return_value = rows

        page = message_service.list_messages(user, conversation_id, limit=2)

        assert len(page.items) == 1
        assert page.has_more is False
        assert page.next_cursor is None

    def test_passes_decoded_cursor_to_repository(self, message_service):
        user = _make_user()
        conversation_id = uuid.uuid4()
        anchor = _make_message(conversation_id=conversation_id)
        cursor = MessageService.encode_cursor(anchor)
        message_service.messages.list_by_conversation.return_value = []

        message_service.list_messages(user, conversation_id, cursor=cursor, limit=10)

        message_service.messages.list_by_conversation.assert_called_once_with(
            conversation_id,
            after_created_at=anchor.created_at,
            after_id=anchor.id,
            limit=11,
        )

    def test_ownership_failure_propagates(self, message_service):
        user = _make_user()
        conversation_id = uuid.uuid4()
        message_service.conversations.get_conversation.side_effect = NotFoundError(
            "Conversation not found"
        )

        with pytest.raises(NotFoundError, match="Conversation not found"):
            message_service.list_messages(user, conversation_id)

        message_service.messages.list_by_conversation.assert_not_called()
