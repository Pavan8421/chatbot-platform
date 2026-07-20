import json
import uuid

import redis


class CacheService:
    """Hot-path Redis cache helpers (prompt / project metadata / file lists)."""

    PROMPT_TTL_SECONDS = 300
    FILES_TTL_SECONDS = 60

    def __init__(self, client: redis.Redis):
        self.client = client

    def prompt_key(self, project_id: uuid.UUID) -> str:
        return f"prompt:project:{project_id}"

    def files_key(self, project_id: uuid.UUID) -> str:
        return f"files:project:{project_id}"

    def conversation_files_key(self, conversation_id: uuid.UUID) -> str:
        return f"files:conversation:{conversation_id}"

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

    def get_project_files(self, project_id: uuid.UUID) -> list[dict] | None:
        try:
            raw = self.client.get(self.files_key(project_id))
        except redis.RedisError:
            return None
        if not raw:
            return None
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return None
        if isinstance(payload, list):
            return payload
        return None

    def set_project_files(self, project_id: uuid.UUID, items: list[dict]) -> None:
        try:
            self.client.setex(
                self.files_key(project_id),
                self.FILES_TTL_SECONDS,
                json.dumps(items),
            )
        except redis.RedisError:
            return

    def invalidate_project_files(self, project_id: uuid.UUID) -> None:
        try:
            self.client.delete(self.files_key(project_id))
        except redis.RedisError:
            return

    def get_conversation_files(self, conversation_id: uuid.UUID) -> list[dict] | None:
        try:
            raw = self.client.get(self.conversation_files_key(conversation_id))
        except redis.RedisError:
            return None
        if not raw:
            return None
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return None
        if isinstance(payload, list):
            return payload
        return None

    def set_conversation_files(
        self,
        conversation_id: uuid.UUID,
        items: list[dict],
    ) -> None:
        try:
            self.client.setex(
                self.conversation_files_key(conversation_id),
                self.FILES_TTL_SECONDS,
                json.dumps(items),
            )
        except redis.RedisError:
            return

    def invalidate_conversation_files(self, conversation_id: uuid.UUID) -> None:
        try:
            self.client.delete(self.conversation_files_key(conversation_id))
        except redis.RedisError:
            return
