import json
import uuid

import redis


class CacheService:
    """Hot-path Redis cache helpers (prompt / project metadata)."""

    PROMPT_TTL_SECONDS = 300

    def __init__(self, client: redis.Redis):
        self.client = client

    def prompt_key(self, project_id: uuid.UUID) -> str:
        return f"prompt:project:{project_id}"

    def get_prompt(self, project_id: uuid.UUID) -> dict | None:
        try:
            raw = self.client.get(self.prompt_key(project_id))
        except redis.RedisError:
            return None
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    def set_prompt(self, project_id: uuid.UUID, payload: dict) -> None:
        try:
            self.client.setex(
                self.prompt_key(project_id),
                self.PROMPT_TTL_SECONDS,
                json.dumps(payload),
            )
        except redis.RedisError:
            # Cache is best-effort; DB remains source of truth.
            return

    def invalidate_prompt(self, project_id: uuid.UUID) -> None:
        try:
            self.client.delete(self.prompt_key(project_id))
        except redis.RedisError:
            return
