import logging
import time
import uuid

import redis
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.models.user import User
from app.repositories.file_repository import FileRepository
from app.repositories.message_repository import MessageRepository
from app.repositories.prompt_repository import PromptRepository
from app.schemas.chat import ChatResponse
from app.schemas.file import MessageFileResponse
from app.schemas.message import MessageResponse
from app.services.cache_service import CacheService
from app.services.conversation_service import ConversationService
from app.services.file_service import FileService
from app.services.llm.base import LLMMessage, LLMProvider
from app.services.llm.openai_responses import OpenAIResponsesProvider
from app.services.rate_limit_service import RateLimitService


logger = logging.getLogger(__name__)


class ChatService:
    def __init__(
        self,
        db: Session,
        redis_client: redis.Redis,
        *,
        llm: LLMProvider | None = None,
        rate_limiter: RateLimitService | None = None,
        file_service: FileService | None = None,
    ):
        self.db = db
        self.messages = MessageRepository(db)
        self.prompts = PromptRepository(db)
        self.files = FileRepository(db)
        self.conversations = ConversationService(db)
        self.cache = CacheService(redis_client)
        self.rate_limiter = rate_limiter or RateLimitService(redis_client)
        self.llm = llm or OpenAIResponsesProvider()
        self.file_service = file_service or FileService(
            db,
            redis_client,
            rate_limiter=self.rate_limiter,
        )

    def chat(
        self,
        user: User,
        conversation_id: uuid.UUID,
        *,
        content: str,
        model: str | None = None,
        file_ids: list[uuid.UUID] | None = None,
    ) -> ChatResponse:
        text = content.strip()
        if not text:
            raise AppError("Message content is required", code="validation_error")

        model_override = model.strip() if model else None
        if model is not None and not model_override:
            raise AppError("Model cannot be empty", code="validation_error")

        started_at = time.perf_counter()
        logger.info(
            "Chat operation started",
            extra={
                "action": "chat",
                "user_id": str(user.id),
                "conversation_id": str(conversation_id),
                "model": model_override,
                "file_count": len(file_ids or []),
            },
        )
        self.rate_limiter.check_chat(user.id)
        conversation = self.conversations.get_conversation(user, conversation_id)
        user_id = user.id
        conversation_db_id = conversation.id
        project_id = conversation.project_id

        user_message = self.messages.create(
            conversation_id=conversation_db_id,
            role="user",
            content=text,
        )
        attached_files = self.file_service.attach_files_to_message(
            user,
            conversation_db_id,
            file_ids or [],
            user_message.id,
        )
        self._commit(
            stage="user_message",
            user_id=user_id,
            conversation_id=conversation_db_id,
            message_id=user_message.id,
        )
        self.db.refresh(user_message)

        prompt = self._load_prompt(project_id)
        history = self.messages.list_recent(
            conversation_db_id,
            limit=get_settings().chat_history_limit,
        )
        llm_messages = [
            LLMMessage(role=row.role, content=row.content)
            for row in history
            if row.role in ("user", "assistant")
        ]
        project_file_ids = self.file_service.list_provider_file_ids(
            project_id,
        )
        conversation_file_ids = self.file_service.list_conversation_provider_file_ids(
            conversation_db_id,
        )
        # Project files first, then conversation-scoped; preserve order, skip dupes.
        merged_file_ids: list[str] = []
        seen: set[str] = set()
        for file_id in [*project_file_ids, *conversation_file_ids]:
            if file_id and file_id not in seen:
                seen.add(file_id)
                merged_file_ids.append(file_id)

        selected_model = model_override or prompt["model"]
        # End the read-only transaction before waiting on external provider I/O.
        self.db.rollback()
        try:
            result = self.llm.generate(
                messages=llm_messages,
                model=selected_model,
                temperature=float(prompt["temperature"]),
                system_prompt=str(prompt.get("system_prompt") or ""),
                file_ids=merged_file_ids or None,
            )
        except AppError:
            logger.warning(
                "Chat generation failed",
                extra={
                    "action": "chat",
                    "stage": "provider_generation",
                    "user_id": str(user_id),
                    "conversation_id": str(conversation_db_id),
                    "model": selected_model,
                },
            )
            raise
        except Exception:
            logger.exception(
                "Unexpected chat generation failure",
                extra={
                    "action": "chat",
                    "stage": "provider_generation",
                    "user_id": str(user_id),
                    "conversation_id": str(conversation_db_id),
                    "model": selected_model,
                },
            )
            raise

        assistant_message = self.messages.create(
            conversation_id=conversation_db_id,
            role="assistant",
            content=result.content,
            token_usage=result.token_usage,
        )
        self._commit(
            stage="assistant_message",
            user_id=user_id,
            conversation_id=conversation_db_id,
            message_id=assistant_message.id,
        )
        self.db.refresh(assistant_message)

        duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
        logger.info(
            "Chat operation completed",
            extra={
                "action": "chat",
                "user_id": str(user_id),
                "project_id": str(project_id),
                "conversation_id": str(conversation_db_id),
                "message_id": str(assistant_message.id),
                "model": selected_model,
                "token_usage": result.token_usage,
                "file_count": len(merged_file_ids),
                "message_count": len(llm_messages),
                "duration_ms": duration_ms,
            },
        )
        return ChatResponse(
            user_message=self._message_response(user_message, attached_files),
            assistant_message=self._message_response(assistant_message),
        )

    @staticmethod
    def _message_response(message, files=None) -> MessageResponse:
        return MessageResponse(
            id=message.id,
            conversation_id=message.conversation_id,
            role=message.role,
            content=message.content,
            token_usage=message.token_usage,
            created_at=message.created_at,
            files=[MessageFileResponse.model_validate(row) for row in (files or [])],
        )

    def _load_prompt(self, project_id: uuid.UUID) -> dict:
        cached = self.cache.get_prompt(project_id)
        if cached and cached.get("model") is not None:
            return {
                "system_prompt": cached.get("system_prompt") or "",
                "model": cached.get("model") or get_settings().openai_model,
                "temperature": cached.get("temperature", 0.7),
            }

        settings = get_settings()
        prompt = self.prompts.get_by_project_id(project_id)
        if prompt is None:
            prompt = self.prompts.create(
                project_id=project_id,
                system_prompt="",
                model=settings.openai_model,
                temperature=0.7,
            )
            self._commit(stage="default_prompt", project_id=project_id)
            self.db.refresh(prompt)

        payload = {
            "id": str(prompt.id),
            "project_id": str(prompt.project_id),
            "system_prompt": prompt.system_prompt,
            "model": prompt.model,
            "temperature": prompt.temperature,
        }
        self.cache.set_prompt(project_id, payload)
        return payload

    def _commit(
        self,
        *,
        stage: str,
        user_id: uuid.UUID | None = None,
        project_id: uuid.UUID | None = None,
        conversation_id: uuid.UUID | None = None,
        message_id: uuid.UUID | None = None,
    ) -> None:
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.exception(
                "Database transaction failed during chat operation",
                extra={
                    "action": "chat",
                    "stage": stage,
                    "user_id": str(user_id) if user_id else None,
                    "project_id": str(project_id) if project_id else None,
                    "conversation_id": (
                        str(conversation_id) if conversation_id else None
                    ),
                    "message_id": str(message_id) if message_id else None,
                },
            )
            raise
