import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import AppError, NotFoundError, ProviderError, RateLimitError
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.services.chat_service import ChatService
from app.services.llm.base import LLMResult


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def redis_client():
    return MagicMock()


@pytest.fixture
def chat_service(db, redis_client):
    service = ChatService(db, redis_client, llm=MagicMock(), rate_limiter=MagicMock())
    service.messages = MagicMock()
    service.prompts = MagicMock()
    service.conversations = MagicMock()
    service.cache = MagicMock()
    service.file_service = MagicMock()
    service.file_service.list_provider_file_ids.return_value = []
    service.file_service.list_conversation_provider_file_ids.return_value = []
    service.file_service.attach_files_to_message.return_value = []
    return service


def _make_user() -> User:
    return User(
        id=uuid.uuid4(),
        name="Test User",
        email="test@example.com",
        password_hash="hash",
    )


def _make_conversation(*, project_id: uuid.UUID | None = None) -> Conversation:
    return Conversation(
        id=uuid.uuid4(),
        project_id=project_id or uuid.uuid4(),
        title="Chat",
    )


def _make_message(
    *,
    conversation_id: uuid.UUID,
    role: str,
    content: str,
    token_usage: int | None = None,
) -> Message:
    message = Message(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        role=role,
        content=content,
        token_usage=token_usage,
    )
    message.created_at = datetime.now(timezone.utc)
    return message


class TestChatService:
    def test_chat_success_saves_pair_and_calls_llm(self, chat_service, db):
        user = _make_user()
        conversation = _make_conversation()
        user_message = _make_message(
            conversation_id=conversation.id,
            role="user",
            content="Hello",
        )
        assistant_message = _make_message(
            conversation_id=conversation.id,
            role="assistant",
            content="Hi there",
            token_usage=12,
        )

        chat_service.conversations.get_conversation.return_value = conversation
        chat_service.messages.create.side_effect = [user_message, assistant_message]
        chat_service.cache.get_prompt.return_value = {
            "system_prompt": "Be helpful",
            "model": "gpt-4o-mini",
            "temperature": 0.2,
        }
        chat_service.messages.list_recent.return_value = [user_message]
        chat_service.llm.generate.return_value = LLMResult(
            content="Hi there",
            token_usage=12,
        )

        result = chat_service.chat(user, conversation.id, content="Hello")

        assert result.user_message.id == user_message.id
        assert result.assistant_message.content == "Hi there"
        chat_service.rate_limiter.check_chat.assert_called_once_with(user.id)
        chat_service.llm.generate.assert_called_once()
        llm_kwargs = chat_service.llm.generate.call_args.kwargs
        assert llm_kwargs["model"] == "gpt-4o-mini"
        assert llm_kwargs["temperature"] == 0.2
        assert llm_kwargs["system_prompt"] == "Be helpful"
        assert llm_kwargs["messages"][0].role == "user"
        assert llm_kwargs["messages"][0].content == "Hello"
        assert llm_kwargs.get("file_ids") in (None, [])
        assert db.commit.call_count == 2
        db.rollback.assert_called_once()
        assert chat_service.messages.create.call_count == 2

    def test_chat_passes_project_file_ids_to_llm(self, chat_service):
        user = _make_user()
        conversation = _make_conversation()
        user_message = _make_message(
            conversation_id=conversation.id,
            role="user",
            content="Summarize the docs",
        )
        assistant_message = _make_message(
            conversation_id=conversation.id,
            role="assistant",
            content="Summary",
        )

        chat_service.conversations.get_conversation.return_value = conversation
        chat_service.messages.create.side_effect = [user_message, assistant_message]
        chat_service.cache.get_prompt.return_value = {
            "system_prompt": "",
            "model": "gpt-4o-mini",
            "temperature": 0.7,
        }
        chat_service.messages.list_recent.return_value = [user_message]
        chat_service.file_service.list_provider_file_ids.return_value = [
            "file-123",
            "file-456",
        ]
        chat_service.llm.generate.return_value = LLMResult(content="Summary")

        chat_service.chat(user, conversation.id, content="Summarize the docs")

        assert chat_service.llm.generate.call_args.kwargs["file_ids"] == [
            "file-123",
            "file-456",
        ]
        chat_service.file_service.list_provider_file_ids.assert_called_once_with(
            conversation.project_id,
        )
        chat_service.file_service.list_conversation_provider_file_ids.assert_called_once_with(
            conversation.id,
        )

    def test_chat_merges_project_and_conversation_file_ids(self, chat_service):
        user = _make_user()
        conversation = _make_conversation()
        user_message = _make_message(
            conversation_id=conversation.id,
            role="user",
            content="Summarize the docs",
        )
        assistant_message = _make_message(
            conversation_id=conversation.id,
            role="assistant",
            content="Summary",
        )

        chat_service.conversations.get_conversation.return_value = conversation
        chat_service.messages.create.side_effect = [user_message, assistant_message]
        chat_service.cache.get_prompt.return_value = {
            "system_prompt": "",
            "model": "gpt-4o-mini",
            "temperature": 0.7,
        }
        chat_service.messages.list_recent.return_value = [user_message]
        chat_service.file_service.list_provider_file_ids.return_value = [
            "file-project",
            "file-shared",
        ]
        chat_service.file_service.list_conversation_provider_file_ids.return_value = [
            "file-shared",
            "file-conversation",
        ]
        chat_service.llm.generate.return_value = LLMResult(content="Summary")

        chat_service.chat(user, conversation.id, content="Summarize the docs")

        assert chat_service.llm.generate.call_args.kwargs["file_ids"] == [
            "file-project",
            "file-shared",
            "file-conversation",
        ]

    def test_chat_links_file_ids_to_user_message(self, chat_service):
        user = _make_user()
        conversation = _make_conversation()
        file_id = uuid.uuid4()
        user_message = _make_message(
            conversation_id=conversation.id,
            role="user",
            content="See attached",
        )
        assistant_message = _make_message(
            conversation_id=conversation.id,
            role="assistant",
            content="Got it",
        )
        attached = MagicMock(
            id=file_id,
            filename="notes.pdf",
            mime_type="application/pdf",
            size=12,
        )

        chat_service.conversations.get_conversation.return_value = conversation
        chat_service.messages.create.side_effect = [user_message, assistant_message]
        chat_service.cache.get_prompt.return_value = {
            "system_prompt": "",
            "model": "gpt-4o-mini",
            "temperature": 0.7,
        }
        chat_service.messages.list_recent.return_value = [user_message]
        chat_service.file_service.attach_files_to_message.return_value = [attached]
        chat_service.llm.generate.return_value = LLMResult(content="Got it")

        result = chat_service.chat(
            user,
            conversation.id,
            content="See attached",
            file_ids=[file_id],
        )

        chat_service.file_service.attach_files_to_message.assert_called_once_with(
            user,
            conversation.id,
            [file_id],
            user_message.id,
        )
        assert len(result.user_message.files) == 1
        assert result.user_message.files[0].filename == "notes.pdf"

    def test_chat_uses_per_send_model_override(self, chat_service):
        user = _make_user()
        conversation = _make_conversation()
        user_message = _make_message(
            conversation_id=conversation.id,
            role="user",
            content="Hello",
        )
        assistant_message = _make_message(
            conversation_id=conversation.id,
            role="assistant",
            content="Hi",
        )

        chat_service.conversations.get_conversation.return_value = conversation
        chat_service.messages.create.side_effect = [user_message, assistant_message]
        chat_service.cache.get_prompt.return_value = {
            "system_prompt": "",
            "model": "gpt-4o-mini",
            "temperature": 0.7,
        }
        chat_service.messages.list_recent.return_value = [user_message]
        chat_service.llm.generate.return_value = LLMResult(content="Hi")

        chat_service.chat(
            user,
            conversation.id,
            content="Hello",
            model="gpt-4o",
        )

        assert chat_service.llm.generate.call_args.kwargs["model"] == "gpt-4o"

    def test_chat_rejects_blank_model_override(self, chat_service):
        user = _make_user()
        with pytest.raises(AppError, match="Model cannot be empty"):
            chat_service.chat(user, uuid.uuid4(), content="Hello", model="   ")

        chat_service.rate_limiter.check_chat.assert_not_called()

    def test_chat_rejects_blank_content(self, chat_service):
        user = _make_user()
        with pytest.raises(AppError, match="Message content is required"):
            chat_service.chat(user, uuid.uuid4(), content="   ")

        chat_service.rate_limiter.check_chat.assert_not_called()
        chat_service.messages.create.assert_not_called()

    def test_chat_propagates_rate_limit(self, chat_service):
        user = _make_user()
        chat_service.rate_limiter.check_chat.side_effect = RateLimitError()

        with pytest.raises(RateLimitError):
            chat_service.chat(user, uuid.uuid4(), content="Hello")

        chat_service.conversations.get_conversation.assert_not_called()

    def test_chat_propagates_ownership_error(self, chat_service):
        user = _make_user()
        conversation_id = uuid.uuid4()
        chat_service.conversations.get_conversation.side_effect = NotFoundError(
            "Conversation not found"
        )

        with pytest.raises(NotFoundError, match="Conversation not found"):
            chat_service.chat(user, conversation_id, content="Hello")

        chat_service.messages.create.assert_not_called()

    def test_chat_loads_prompt_from_db_when_cache_miss(self, chat_service):
        user = _make_user()
        conversation = _make_conversation()
        user_message = _make_message(
            conversation_id=conversation.id,
            role="user",
            content="Hi",
        )
        assistant_message = _make_message(
            conversation_id=conversation.id,
            role="assistant",
            content="Hello",
        )
        prompt = MagicMock(
            id=uuid.uuid4(),
            project_id=conversation.project_id,
            system_prompt="From DB",
            model="gpt-4o-mini",
            temperature=0.5,
        )

        chat_service.conversations.get_conversation.return_value = conversation
        chat_service.messages.create.side_effect = [user_message, assistant_message]
        chat_service.cache.get_prompt.return_value = None
        chat_service.prompts.get_by_project_id.return_value = prompt
        chat_service.messages.list_recent.return_value = [user_message]
        chat_service.llm.generate.return_value = LLMResult(content="Hello")

        chat_service.chat(user, conversation.id, content="Hi")

        chat_service.cache.set_prompt.assert_called_once()
        assert chat_service.llm.generate.call_args.kwargs["system_prompt"] == "From DB"

    def test_chat_propagates_provider_error(self, chat_service, db):
        user = _make_user()
        conversation = _make_conversation()
        user_message = _make_message(
            conversation_id=conversation.id,
            role="user",
            content="Hello",
        )

        chat_service.conversations.get_conversation.return_value = conversation
        chat_service.messages.create.return_value = user_message
        chat_service.cache.get_prompt.return_value = {
            "system_prompt": "",
            "model": "gpt-4o-mini",
            "temperature": 0.7,
        }
        chat_service.messages.list_recent.return_value = [user_message]
        chat_service.llm.generate.side_effect = ProviderError("boom")

        with pytest.raises(ProviderError, match="boom"):
            chat_service.chat(user, conversation.id, content="Hello")

        assert db.commit.call_count == 1
        db.rollback.assert_called_once()
        assert chat_service.messages.create.call_count == 1
