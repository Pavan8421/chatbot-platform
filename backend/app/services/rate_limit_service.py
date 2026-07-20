import uuid

import redis

from app.core.config import get_settings
from app.core.exceptions import RateLimitError


class RateLimitService:
    """
    Simple Redis fixed-window counters.

    Fail-open on Redis errors so chat remains available if Redis is down.
    Phase 9 can harden policy / middleware wiring.
    """

    def __init__(self, client: redis.Redis, *, enabled: bool = True):
        self.client = client
        self.enabled = enabled

    def check_chat(self, user_id: uuid.UUID) -> None:
        settings = get_settings()
        self._check(
            key=f"rl:chat:{user_id}",
            limit=settings.chat_rate_limit,
            window_seconds=settings.chat_rate_window_seconds,
            action="chat",
        )

    def check_upload(self, user_id: uuid.UUID) -> None:
        settings = get_settings()
        self._check(
            key=f"rl:upload:{user_id}",
            limit=settings.upload_rate_limit,
            window_seconds=settings.upload_rate_window_seconds,
            action="upload",
        )

    def _check(self, *, key: str, limit: int, window_seconds: int, action: str) -> None:
        if not self.enabled or limit <= 0:
            return

        try:
            count = self.client.incr(key)
            if count == 1:
                self.client.expire(key, window_seconds)
        except redis.RedisError:
            return

        if count > limit:
            raise RateLimitError(f"Rate limit exceeded for {action}")
