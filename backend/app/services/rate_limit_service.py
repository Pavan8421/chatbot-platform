import hashlib
import hmac
import logging
import math
import uuid

import redis

from app.core.config import get_settings
from app.core.exceptions import RateLimitError


logger = logging.getLogger(__name__)

FIXED_WINDOW_SCRIPT = """
local count = redis.call("INCR", KEYS[1])
local ttl = redis.call("PTTL", KEYS[1])
if count == 1 or ttl < 0 then
    redis.call("PEXPIRE", KEYS[1], ARGV[1])
    ttl = redis.call("PTTL", KEYS[1])
end
return {count, ttl}
"""


class RateLimitService:
    """
    Simple Redis fixed-window counters.

    Fail-open on Redis errors so application flows remain available.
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
            user_id=user_id,
        )

    def check_upload(self, user_id: uuid.UUID) -> None:
        settings = get_settings()
        self._check(
            key=f"rl:upload:{user_id}",
            limit=settings.upload_rate_limit,
            window_seconds=settings.upload_rate_window_seconds,
            action="upload",
            user_id=user_id,
        )

    def check_login(self, client_ip: str) -> None:
        settings = get_settings()
        self._check(
            key=self._auth_key(
                "login",
                client_ip,
                secret=settings.jwt_secret_key,
            ),
            limit=settings.auth_login_rate_limit,
            window_seconds=settings.auth_login_rate_window_seconds,
            action="auth_login",
        )

    def check_register(self, client_ip: str) -> None:
        settings = get_settings()
        self._check(
            key=self._auth_key(
                "register",
                client_ip,
                secret=settings.jwt_secret_key,
            ),
            limit=settings.auth_register_rate_limit,
            window_seconds=settings.auth_register_rate_window_seconds,
            action="auth_register",
        )

    def check_refresh(self, client_ip: str) -> None:
        settings = get_settings()
        self._check(
            key=self._auth_key(
                "refresh",
                client_ip,
                secret=settings.jwt_secret_key,
            ),
            limit=settings.auth_refresh_rate_limit,
            window_seconds=settings.auth_refresh_rate_window_seconds,
            action="auth_refresh",
        )

    def _check(
        self,
        *,
        key: str,
        limit: int,
        window_seconds: int,
        action: str,
        user_id: uuid.UUID | None = None,
    ) -> None:
        if not self.enabled or limit <= 0:
            logger.debug(
                "Rate limit check skipped",
                extra={
                    "action": action,
                    "user_id": str(user_id) if user_id else None,
                },
            )
            return

        try:
            result = self.client.eval(
                FIXED_WINDOW_SCRIPT,
                1,
                key,
                window_seconds * 1000,
            )
            count = int(result[0])
            ttl = int(result[1])
        except redis.RedisError:
            logger.warning(
                "Redis rate limit check failed open",
                extra={
                    "action": action,
                    "user_id": str(user_id) if user_id else None,
                    "rate_limit": limit,
                },
                exc_info=True,
            )
            return

        if count > limit:
            retry_after = (
                max(1, math.ceil(ttl / 1000))
                if ttl >= 0
                else window_seconds
            )
            logger.warning(
                "Rate limit exceeded",
                extra={
                    "action": action,
                    "user_id": str(user_id) if user_id else None,
                    "rate_limit": limit,
                    "rate_count": count,
                },
            )
            raise RateLimitError(retry_after=retry_after)
        logger.debug(
            "Rate limit check passed",
            extra={
                "action": action,
                "user_id": str(user_id) if user_id else None,
                "rate_limit": limit,
                "rate_count": count,
            },
        )

    @staticmethod
    def _auth_key(action: str, client_ip: str, *, secret: str) -> str:
        digest = hmac.new(
            secret.encode("utf-8"),
            f"rate-limit:{client_ip}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return f"rl:auth:{action}:ip:{digest}"
