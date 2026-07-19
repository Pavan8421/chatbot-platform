from collections.abc import Generator

import redis
from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.redis import get_redis_client
from app.db.session import get_db


def get_database_session() -> Generator[Session, None, None]:
    yield from get_db()


def get_redis() -> redis.Redis:
    return get_redis_client()


# Auth dependency (get_current_user) is added in Phase 1.
DbSession = Depends(get_database_session)
RedisClient = Depends(get_redis)
