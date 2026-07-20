from collections.abc import Generator

import redis
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import UnauthorizedError
from app.db.redis import get_redis_client
from app.db.session import get_db
from app.models.user import User
from app.services.auth_service import AuthService
from app.services.chat_service import ChatService
from app.services.conversation_service import ConversationService
from app.services.file_service import FileService
from app.services.message_service import MessageService
from app.services.project_service import ProjectService
from app.services.prompt_service import PromptService
from app.services.rate_limit_service import RateLimitService
from app.services.llm.openai_files import OpenAIFilesClient
from app.services.llm.openai_responses import OpenAIResponsesProvider

bearer_scheme = HTTPBearer(auto_error=False)


def get_database_session() -> Generator[Session, None, None]:
    yield from get_db()


def get_redis() -> redis.Redis:
    return get_redis_client()


def get_auth_service(db: Session = Depends(get_database_session)) -> AuthService:
    return AuthService(db)


def get_project_service(db: Session = Depends(get_database_session)) -> ProjectService:
    return ProjectService(db)


def get_prompt_service(
    db: Session = Depends(get_database_session),
    redis_client: redis.Redis = Depends(get_redis),
) -> PromptService:
    return PromptService(db, redis_client)


def get_conversation_service(
    db: Session = Depends(get_database_session),
) -> ConversationService:
    return ConversationService(db)


def get_message_service(
    db: Session = Depends(get_database_session),
) -> MessageService:
    return MessageService(db)


def get_rate_limit_service(
    redis_client: redis.Redis = Depends(get_redis),
) -> RateLimitService:
    return RateLimitService(redis_client)


def get_file_service(
    db: Session = Depends(get_database_session),
    redis_client: redis.Redis = Depends(get_redis),
    rate_limiter: RateLimitService = Depends(get_rate_limit_service),
) -> FileService:
    return FileService(
        db,
        redis_client,
        files_client=OpenAIFilesClient(),
        rate_limiter=rate_limiter,
    )


def get_chat_service(
    db: Session = Depends(get_database_session),
    redis_client: redis.Redis = Depends(get_redis),
    rate_limiter: RateLimitService = Depends(get_rate_limit_service),
    file_service: FileService = Depends(get_file_service),
) -> ChatService:
    return ChatService(
        db,
        redis_client,
        llm=OpenAIResponsesProvider(),
        rate_limiter=rate_limiter,
        file_service=file_service,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth_service: AuthService = Depends(get_auth_service),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Not authenticated")
    return auth_service.get_user_from_access_token(credentials.credentials)
