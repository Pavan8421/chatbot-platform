import uuid

import redis
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFoundError, ProviderError
from app.models.project_file import ProjectFile
from app.models.user import User
from app.repositories.file_repository import FileRepository
from app.schemas.file import ProjectFileResponse
from app.services.cache_service import CacheService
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

    def upload_project_file(
        self,
        user: User,
        project_id: uuid.UUID,
        *,
        filename: str,
        content: bytes,
        mime_type: str | None = None,
    ) -> ProjectFile:
        cleaned_name = (filename or "").strip()
        if not cleaned_name:
            raise AppError("Filename is required", code="validation_error")
        if not content:
            raise AppError("File content is required", code="validation_error")
        if len(content) > MAX_UPLOAD_BYTES:
            raise AppError("File exceeds 25MB limit", code="validation_error")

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

        try:
            self.files_client.delete(row.provider_file_id)
        except ProviderError:
            # Best-effort provider delete; still remove DB row.
            pass

        self.files.delete(row)
        self.db.commit()
        self.cache.invalidate_project_files(project_id)
