import uuid

import redis
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFoundError, ProviderError
from app.models.conversation_file import ConversationFile
from app.models.project_file import ProjectFile
from app.models.user import User
from app.repositories.file_repository import FileRepository
from app.schemas.file import ConversationFileResponse, ProjectFileResponse
from app.services.cache_service import CacheService
from app.services.conversation_service import ConversationService
from app.services.llm.openai_files import OpenAIFilesClient
from app.services.project_service import ProjectService
from app.services.rate_limit_service import RateLimitService

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB


class FileService:
    def __init__(
        self,
        db: Session,
        redis_client: redis.Redis,
        *,
        files_client: OpenAIFilesClient | None = None,
        rate_limiter: RateLimitService | None = None,
    ):
        self.db = db
        self.files = FileRepository(db)
        self.projects = ProjectService(db)
        self.conversations = ConversationService(db)
        self.cache = CacheService(redis_client)
        self.files_client = files_client or OpenAIFilesClient()
        self.rate_limiter = rate_limiter or RateLimitService(redis_client)

    def list_project_files(self, user: User, project_id: uuid.UUID) -> list[ProjectFile]:
        self.projects.get_project(user, project_id)
        rows = self.files.list_by_project(project_id)
        self.cache.set_project_files(
            project_id,
            [ProjectFileResponse.model_validate(row).model_dump(mode="json") for row in rows],
        )
        return rows

    def list_provider_file_ids(self, project_id: uuid.UUID) -> list[str]:
        """Used by chat context (ownership already verified via conversation)."""
        cached = self.cache.get_project_files(project_id)
        if cached is not None:
            ids = [
                str(item["provider_file_id"])
                for item in cached
                if item.get("provider_file_id")
            ]
            if ids or cached == []:
                return ids

        rows = self.files.list_by_project(project_id)
        self.cache.set_project_files(
            project_id,
            [ProjectFileResponse.model_validate(row).model_dump(mode="json") for row in rows],
        )
        return [row.provider_file_id for row in rows]

    def list_conversation_files(
        self,
        user: User,
        conversation_id: uuid.UUID,
    ) -> list[ConversationFile]:
        self.conversations.get_conversation(user, conversation_id)
        rows = self.files.list_by_conversation(conversation_id)
        self.cache.set_conversation_files(
            conversation_id,
            [
                ConversationFileResponse.model_validate(row).model_dump(mode="json")
                for row in rows
            ],
        )
        return rows

    def list_conversation_provider_file_ids(
        self,
        conversation_id: uuid.UUID,
    ) -> list[str]:
        """Used by chat context (ownership already verified via conversation)."""
        cached = self.cache.get_conversation_files(conversation_id)
        if cached is not None:
            ids = [
                str(item["provider_file_id"])
                for item in cached
                if item.get("provider_file_id")
            ]
            if ids or cached == []:
                return ids

        rows = self.files.list_by_conversation(conversation_id)
        self.cache.set_conversation_files(
            conversation_id,
            [
                ConversationFileResponse.model_validate(row).model_dump(mode="json")
                for row in rows
            ],
        )
        return [row.provider_file_id for row in rows]

    def upload_project_file(
        self,
        user: User,
        project_id: uuid.UUID,
        *,
        filename: str,
        content: bytes,
        mime_type: str | None = None,
    ) -> ProjectFile:
        cleaned_name, content = self._validate_upload(filename, content)
        self.rate_limiter.check_upload(user.id)
        self.projects.get_project(user, project_id)

        uploaded = self.files_client.upload(
            content=content,
            filename=cleaned_name,
            mime_type=mime_type,
        )

        row = self.files.create(
            project_id=project_id,
            provider_file_id=uploaded.id,
            filename=cleaned_name,
            mime_type=mime_type,
            size=len(content),
        )
        self.db.commit()
        self.db.refresh(row)
        self.cache.invalidate_project_files(project_id)
        return row

    def upload_conversation_file(
        self,
        user: User,
        conversation_id: uuid.UUID,
        *,
        filename: str,
        content: bytes,
        mime_type: str | None = None,
    ) -> ConversationFile:
        cleaned_name, content = self._validate_upload(filename, content)
        self.rate_limiter.check_upload(user.id)
        self.conversations.get_conversation(user, conversation_id)

        uploaded = self.files_client.upload(
            content=content,
            filename=cleaned_name,
            mime_type=mime_type,
        )

        row = self.files.create_conversation_file(
            conversation_id=conversation_id,
            provider_file_id=uploaded.id,
            filename=cleaned_name,
            mime_type=mime_type,
            size=len(content),
        )
        self.db.commit()
        self.db.refresh(row)
        self.cache.invalidate_conversation_files(conversation_id)
        return row

    def delete_project_file(
        self,
        user: User,
        project_id: uuid.UUID,
        file_id: uuid.UUID,
    ) -> None:
        self.projects.get_project(user, project_id)
        row = self.files.get_by_id(file_id)
        if row is None or row.project_id != project_id:
            raise NotFoundError("File not found")

        self._best_effort_provider_delete(row.provider_file_id)
        self.files.delete(row)
        self.db.commit()
        self.cache.invalidate_project_files(project_id)

    def delete_conversation_file(
        self,
        user: User,
        conversation_id: uuid.UUID,
        file_id: uuid.UUID,
    ) -> None:
        self.conversations.get_conversation(user, conversation_id)
        row = self.files.get_conversation_file_by_id(file_id)
        if row is None or row.conversation_id != conversation_id:
            raise NotFoundError("File not found")

        self._best_effort_provider_delete(row.provider_file_id)
        self.files.delete_conversation_file(row)
        self.db.commit()
        self.cache.invalidate_conversation_files(conversation_id)

    def attach_files_to_message(
        self,
        user: User,
        conversation_id: uuid.UUID,
        file_ids: list[uuid.UUID],
        message_id: uuid.UUID,
    ) -> list[ConversationFile]:
        """Link already-uploaded conversation files to a user message."""
        if not file_ids:
            return []

        self.conversations.get_conversation(user, conversation_id)
        unique_ids = list(dict.fromkeys(file_ids))
        rows = self.files.link_to_message(
            conversation_id=conversation_id,
            file_ids=unique_ids,
            message_id=message_id,
        )
        if len(rows) != len(unique_ids):
            raise NotFoundError("One or more files were not found")

        self.cache.invalidate_conversation_files(conversation_id)
        return rows

    def _validate_upload(self, filename: str, content: bytes) -> tuple[str, bytes]:
        cleaned_name = (filename or "").strip()
        if not cleaned_name:
            raise AppError("Filename is required", code="validation_error")
        if not content:
            raise AppError("File content is required", code="validation_error")
        if len(content) > MAX_UPLOAD_BYTES:
            raise AppError("File exceeds 25MB limit", code="validation_error")
        return cleaned_name, content

    def _best_effort_provider_delete(self, provider_file_id: str) -> None:
        try:
            self.files_client.delete(provider_file_id)
        except ProviderError:
            # Best-effort provider delete; still remove DB row.
            pass
