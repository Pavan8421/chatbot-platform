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
from app.services.conversation_service import ConversationService
from app.services.project_service import ProjectService
from app.services.prompt_service import PromptService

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


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    auth_service: AuthService = Depends(get_auth_service),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Not authenticated")
    return auth_service.get_user_from_access_token(credentials.credentials)
