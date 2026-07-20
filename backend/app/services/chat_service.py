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
from app.schemas.message import MessageResponse
from app.services.cache_service import CacheService
from app.services.conversation_service import ConversationService
from app.services.file_service import FileService
from app.services.llm.base import LLMMessage, LLMProvider
from app.services.llm.openai_responses import OpenAIResponsesProvider
from app.services.rate_limit_service import RateLimitService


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
    ) -> ChatResponse:
        text = content.strip()
        if not text:
            raise AppError("Message content is required", code="validation_error")

        model_override = model.strip() if model else None
        if model is not None and not model_override:
            raise AppError("Model cannot be empty", code="validation_error")

        self.rate_limiter.check_chat(user.id)
        conversation = self.conversations.get_conversation(user, conversation_id)

        user_message = self.messages.create(
            conversation_id=conversation.id,
            role="user",
            content=text,
        )
        self.db.commit()
        self.db.refresh(user_message)

        prompt = self._load_prompt(conversation.project_id)
        history = self.messages.list_recent(
            conversation.id,
            limit=get_settings().chat_history_limit,
        )
        llm_messages = [
            LLMMessage(role=row.role, content=row.content)
            for row in history
            if row.role in ("user", "assistant")
        ]
        file_ids = self.file_service.list_provider_file_ids(conversation.project_id)

        result = self.llm.generate(
            messages=llm_messages,
            model=model_override or prompt["model"],
            temperature=float(prompt["temperature"]),
            system_prompt=str(prompt.get("system_prompt") or ""),
            file_ids=file_ids or None,
        )

        assistant_message = self.messages.create(
            conversation_id=conversation.id,
            role="assistant",
            content=result.content,
            token_usage=result.token_usage,
        )
        self.db.commit()
        self.db.refresh(assistant_message)

        return ChatResponse(
            user_message=MessageResponse.model_validate(user_message),
            assistant_message=MessageResponse.model_validate(assistant_message),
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
            self.db.commit()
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
