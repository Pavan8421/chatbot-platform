import logging
import uuid

import redis
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.prompt import Prompt
from app.models.user import User
from app.repositories.prompt_repository import PromptRepository
from app.services.cache_service import CacheService
from app.services.project_service import ProjectService


logger = logging.getLogger(__name__)


class PromptService:
    def __init__(self, db: Session, redis_client: redis.Redis):
        self.db = db
        self.prompts = PromptRepository(db)
        self.projects = ProjectService(db)
        self.cache = CacheService(redis_client)

    def get_prompt(self, user: User, project_id: uuid.UUID) -> Prompt:
        """Return project prompt; create a default row if missing (lazy)."""
        self.projects.get_project(user, project_id)
        prompt = self._get_or_create_default(project_id)
        self.cache.set_prompt(project_id, self._to_cache_payload(prompt))
        return prompt

    def upsert_prompt(
        self,
        user: User,
        project_id: uuid.UUID,
        *,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
    ) -> Prompt:
        self.projects.get_project(user, project_id)

        prompt = self.prompts.get_by_project_id(project_id)
        settings = get_settings()
        if prompt is None:
            prompt = self.prompts.create(
                project_id=project_id,
                system_prompt=system_prompt if system_prompt is not None else "",
                model=model if model is not None else settings.openai_model,
                temperature=temperature if temperature is not None else 0.7,
            )
        else:
            prompt = self.prompts.update(
                prompt,
                system_prompt=system_prompt,
                model=model,
                temperature=temperature,
            )

        self._commit(
            action="prompt_upsert",
            project_id=project_id,
            user_id=user.id,
        )
        self.db.refresh(prompt)
        self.cache.invalidate_prompt(project_id)
        self.cache.set_prompt(project_id, self._to_cache_payload(prompt))
        logger.info(
            "Project prompt update completed",
            extra={
                "action": "prompt_upsert",
                "user_id": str(user.id),
                "project_id": str(project_id),
                "model": prompt.model,
            },
        )
        return prompt

    def _get_or_create_default(self, project_id: uuid.UUID) -> Prompt:
        prompt = self.prompts.get_by_project_id(project_id)
        if prompt is not None:
            return prompt

        settings = get_settings()
        prompt = self.prompts.create(
            project_id=project_id,
            system_prompt="",
            model=settings.openai_model,
            temperature=0.7,
        )
        self._commit(action="prompt_default_create", project_id=project_id)
        self.db.refresh(prompt)
        logger.info(
            "Default project prompt created",
            extra={
                "action": "prompt_default_create",
                "project_id": str(project_id),
                "model": prompt.model,
            },
        )
        return prompt

    @staticmethod
    def _to_cache_payload(prompt: Prompt) -> dict:
        return {
            "id": str(prompt.id),
            "project_id": str(prompt.project_id),
            "system_prompt": prompt.system_prompt,
            "model": prompt.model,
            "temperature": prompt.temperature,
        }

    def _commit(
        self,
        *,
        action: str,
        project_id: uuid.UUID,
        user_id: uuid.UUID | None = None,
    ) -> None:
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.exception(
                "Database transaction failed during prompt operation",
                extra={
                    "action": action,
                    "user_id": str(user_id) if user_id else None,
                    "project_id": str(project_id),
                },
            )
            raise
