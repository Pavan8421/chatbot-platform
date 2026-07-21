import uuid
from unittest.mock import MagicMock

import pytest

from app.core.exceptions import AppError, NotFoundError, ProviderError, RateLimitError
from app.models.conversation_file import ConversationFile
from app.models.project_file import ProjectFile
from app.models.user import User
from app.services.file_service import FileService
from app.services.llm.openai_files import UploadedProviderFile


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def redis_client():
    return MagicMock()


@pytest.fixture
def file_service(db, redis_client):
    service = FileService(
        db,
        redis_client,
        files_client=MagicMock(),
        rate_limiter=MagicMock(),
    )
    service.files = MagicMock()
    service.projects = MagicMock()
    service.conversations = MagicMock()
    service.cache = MagicMock()
    return service


def _make_user() -> User:
    return User(
        id=uuid.uuid4(),
        name="Test User",
        email="test@example.com",
        password_hash="hash",
    )


def _make_file(*, project_id: uuid.UUID | None = None) -> ProjectFile:
    return ProjectFile(
        id=uuid.uuid4(),
        project_id=project_id or uuid.uuid4(),
        provider_file_id="file-abc",
        filename="notes.pdf",
        mime_type="application/pdf",
        size=12,
    )


def _make_conversation_file(
    *,
    conversation_id: uuid.UUID | None = None,
) -> ConversationFile:
    return ConversationFile(
        id=uuid.uuid4(),
        conversation_id=conversation_id or uuid.uuid4(),
        provider_file_id="file-conv",
        filename="chat.pdf",
        mime_type="application/pdf",
        size=20,
    )


class TestUploadProjectFile:
    def test_upload_success(self, file_service, db):
        user = _make_user()
        project_id = uuid.uuid4()
        created = _make_file(project_id=project_id)
        file_service.files_client.upload.return_value = UploadedProviderFile(
            id="file-abc",
            filename="notes.pdf",
            bytes=12,
            purpose="user_data",
        )
        file_service.files.create.return_value = created

        result = file_service.upload_project_file(
            user,
            project_id,
            filename="notes.pdf",
            content=b"hello world!",
            mime_type="application/pdf",
        )

        assert result is created
        file_service.rate_limiter.check_upload.assert_called_once_with(user.id)
        file_service.projects.get_project.assert_called_once_with(user, project_id)
        file_service.files_client.upload.assert_called_once()
        file_service.cache.invalidate_project_files.assert_called_once_with(project_id)
        db.commit.assert_called_once()
        db.rollback.assert_called_once()

    def test_upload_rejects_empty_content(self, file_service):
        user = _make_user()
        with pytest.raises(AppError, match="File content is required"):
            file_service.upload_project_file(
                user,
                uuid.uuid4(),
                filename="notes.pdf",
                content=b"",
            )
        file_service.rate_limiter.check_upload.assert_not_called()

    def test_upload_propagates_rate_limit(self, file_service):
        user = _make_user()
        file_service.rate_limiter.check_upload.side_effect = RateLimitError()
        with pytest.raises(RateLimitError):
            file_service.upload_project_file(
                user,
                uuid.uuid4(),
                filename="notes.pdf",
                content=b"data",
            )


class TestDeleteProjectFile:
    def test_delete_success(self, file_service, db):
        user = _make_user()
        project_id = uuid.uuid4()
        row = _make_file(project_id=project_id)
        file_service.files.get_by_id.return_value = row

        file_service.delete_project_file(user, project_id, row.id)

        file_service.files_client.delete.assert_called_once_with("file-abc")
        file_service.files.delete.assert_called_once_with(row)
        file_service.cache.invalidate_project_files.assert_called_once_with(project_id)
        db.commit.assert_called_once()
        db.rollback.assert_called_once()

    def test_delete_continues_if_provider_fails(self, file_service, db):
        user = _make_user()
        project_id = uuid.uuid4()
        row = _make_file(project_id=project_id)
        file_service.files.get_by_id.return_value = row
        file_service.files_client.delete.side_effect = ProviderError("gone")

        file_service.delete_project_file(user, project_id, row.id)

        file_service.files.delete.assert_called_once_with(row)
        db.commit.assert_called_once()

    def test_delete_not_found(self, file_service):
        user = _make_user()
        file_service.files.get_by_id.return_value = None
        with pytest.raises(NotFoundError, match="File not found"):
            file_service.delete_project_file(user, uuid.uuid4(), uuid.uuid4())


class TestListProviderFileIds:
    def test_uses_cache_when_present(self, file_service):
        project_id = uuid.uuid4()
        file_service.cache.get_project_files.return_value = [
            {"provider_file_id": "file-1"},
            {"provider_file_id": "file-2"},
        ]

        assert file_service.list_provider_file_ids(project_id) == ["file-1", "file-2"]
        file_service.files.list_by_project.assert_not_called()


class TestUploadConversationFile:
    def test_upload_success(self, file_service, db):
        user = _make_user()
        conversation_id = uuid.uuid4()
        created = _make_conversation_file(conversation_id=conversation_id)
        file_service.files_client.upload.return_value = UploadedProviderFile(
            id="file-conv",
            filename="chat.pdf",
            bytes=20,
            purpose="user_data",
        )
        file_service.files.create_conversation_file.return_value = created

        result = file_service.upload_conversation_file(
            user,
            conversation_id,
            filename="chat.pdf",
            content=b"conversation file bytes",
            mime_type="application/pdf",
        )

        assert result is created
        file_service.rate_limiter.check_upload.assert_called_once_with(user.id)
        file_service.conversations.get_conversation.assert_called_once_with(
            user,
            conversation_id,
        )
        file_service.files_client.upload.assert_called_once()
        file_service.cache.invalidate_conversation_files.assert_called_once_with(
            conversation_id,
        )
        db.commit.assert_called_once()
        db.rollback.assert_called_once()

    def test_upload_rejects_empty_content(self, file_service):
        user = _make_user()
        with pytest.raises(AppError, match="File content is required"):
            file_service.upload_conversation_file(
                user,
                uuid.uuid4(),
                filename="chat.pdf",
                content=b"",
            )
        file_service.rate_limiter.check_upload.assert_not_called()


class TestDeleteConversationFile:
    def test_delete_success(self, file_service, db):
        user = _make_user()
        conversation_id = uuid.uuid4()
        row = _make_conversation_file(conversation_id=conversation_id)
        file_service.files.get_conversation_file_by_id.return_value = row

        file_service.delete_conversation_file(user, conversation_id, row.id)

        file_service.files_client.delete.assert_called_once_with("file-conv")
        file_service.files.delete_conversation_file.assert_called_once_with(row)
        file_service.cache.invalidate_conversation_files.assert_called_once_with(
            conversation_id,
        )
        db.commit.assert_called_once()
        db.rollback.assert_called_once()

    def test_delete_continues_if_provider_fails(self, file_service, db):
        user = _make_user()
        conversation_id = uuid.uuid4()
        row = _make_conversation_file(conversation_id=conversation_id)
        file_service.files.get_conversation_file_by_id.return_value = row
        file_service.files_client.delete.side_effect = ProviderError("gone")

        file_service.delete_conversation_file(user, conversation_id, row.id)

        file_service.files.delete_conversation_file.assert_called_once_with(row)
        db.commit.assert_called_once()

    def test_delete_not_found(self, file_service):
        user = _make_user()
        file_service.files.get_conversation_file_by_id.return_value = None
        with pytest.raises(NotFoundError, match="File not found"):
            file_service.delete_conversation_file(user, uuid.uuid4(), uuid.uuid4())


class TestListConversationProviderFileIds:
    def test_uses_cache_when_present(self, file_service):
        conversation_id = uuid.uuid4()
        file_service.cache.get_conversation_files.return_value = [
            {"provider_file_id": "file-a"},
            {"provider_file_id": "file-b"},
        ]

        assert file_service.list_conversation_provider_file_ids(conversation_id) == [
            "file-a",
            "file-b",
        ]
        file_service.files.list_by_conversation.assert_not_called()
