import uuid
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import AppError, NotFoundError
from app.models.conversation import Conversation
from app.models.user import User
from app.services.conversation_service import ConversationService


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def conversation_service(db):
    service = ConversationService(db)
    service.conversations = MagicMock()
    service.projects = MagicMock()
    service.project_repo = MagicMock()
    return service


def _make_user() -> User:
    return User(
        id=uuid.uuid4(),
        name="Test User",
        email="test@example.com",
        password_hash="hash",
    )


def _make_conversation(*, project_id: uuid.UUID | None = None, title: str = "Chat") -> Conversation:
    return Conversation(
        id=uuid.uuid4(),
        project_id=project_id or uuid.uuid4(),
        title=title,
    )


class TestCreateConversation:
    def test_uses_provided_title(self, conversation_service, db):
        user = _make_user()
        project_id = uuid.uuid4()
        created = _make_conversation(project_id=project_id, title="My chat")
        conversation_service.conversations.create.return_value = created

        result = conversation_service.create_conversation(
            user,
            project_id,
            title="My chat",
        )

        assert result is created
        conversation_service.conversations.create.assert_called_once_with(
            project_id=project_id,
            title="My chat",
        )
        db.commit.assert_called_once()

    def test_defaults_to_numbered_title(self, conversation_service, db):
        user = _make_user()
        project_id = uuid.uuid4()
        conversation_service.conversations.count_by_project.return_value = 2
        created = _make_conversation(project_id=project_id, title="Conversation 3")
        conversation_service.conversations.create.return_value = created

        conversation_service.create_conversation(user, project_id, title=None)

        conversation_service.conversations.create.assert_called_once_with(
            project_id=project_id,
            title="Conversation 3",
        )


class TestUpdateConversation:
    def test_updates_title(self, conversation_service, db):
        user = _make_user()
        conversation = _make_conversation(title="Old")
        project = MagicMock(user_id=user.id)
        conversation_service.conversations.get_by_id.return_value = conversation
        conversation_service.project_repo.get_by_id.return_value = project
        conversation_service.conversations.update.return_value = conversation

        result = conversation_service.update_conversation(
            user,
            conversation.id,
            title="Renamed",
        )

        assert result is conversation
        conversation_service.conversations.update.assert_called_once_with(
            conversation,
            title="Renamed",
        )
        db.commit.assert_called_once()

    def test_rejects_blank_title(self, conversation_service):
        user = _make_user()
        with pytest.raises(AppError, match="Title is required"):
            conversation_service.update_conversation(
                user,
                uuid.uuid4(),
                title="   ",
            )

        conversation_service.conversations.get_by_id.assert_not_called()

    def test_rejects_unowned_conversation(self, conversation_service):
        user = _make_user()
        conversation = _make_conversation()
        conversation_service.conversations.get_by_id.return_value = conversation
        conversation_service.project_repo.get_by_id.return_value = MagicMock(
            user_id=uuid.uuid4()
        )

        with pytest.raises(NotFoundError, match="Conversation not found"):
            conversation_service.update_conversation(
                user,
                conversation.id,
                title="Nope",
            )
