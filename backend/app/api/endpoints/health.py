import logging

import redis
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_database_session, get_redis
from app.core.error_handlers import error_response
from app.db.redis import ping_redis

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health", response_model=None)
def health_check(
    db: Session = Depends(get_database_session),
    _: redis.Redis = Depends(get_redis),
) -> dict | JSONResponse:
    db_ok = False
    redis_ok = False

    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        logger.warning(
            "Database health check failed",
            extra={
                "action": "health_check",
                "stage": "database",
                "error_type": type(exc).__name__,
            },
        )

    try:
        redis_ok = ping_redis()
    except Exception as exc:
        logger.warning(
            "Redis health check failed",
            extra={
                "action": "health_check",
                "stage": "redis",
                "error_type": type(exc).__name__,
            },
        )

    if not db_ok or not redis_ok:
        return error_response(
            status_code=503,
            detail="Service dependencies are unavailable",
            code="service_unavailable",
        )

    return {
        "status": "ok",
        "database": "up",
        "redis": "up",
    }
