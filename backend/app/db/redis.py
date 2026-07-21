from functools import lru_cache

import redis

from app.core.config import Settings, get_settings


def create_redis_client(settings: Settings) -> redis.Redis:
    return redis.Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=settings.redis_connect_timeout_seconds,
        socket_timeout=settings.redis_socket_timeout_seconds,
        retry_on_timeout=False,
    )


@lru_cache
def get_redis_client() -> redis.Redis:
    return create_redis_client(get_settings())


def ping_redis() -> bool:
    client = get_redis_client()
    return bool(client.ping())
