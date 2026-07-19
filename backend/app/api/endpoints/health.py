import redis
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_database_session, get_redis
from app.db.redis import ping_redis

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(
    db: Session = Depends(get_database_session),
    _: redis.Redis = Depends(get_redis),
) -> dict:
    db_ok = False
    redis_ok = False
    errors: list[str] = []

    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:  # noqa: BLE001 - surface status in health payload
        errors.append(f"database: {exc}")

    try:
        redis_ok = ping_redis()
    except Exception as exc:  # noqa: BLE001
        errors.append(f"redis: {exc}")

    status = "ok" if db_ok and redis_ok else "degraded"
    payload: dict = {
        "status": status,
        "database": "up" if db_ok else "down",
        "redis": "up" if redis_ok else "down",
    }
    if errors:
        payload["errors"] = errors
    return payload
