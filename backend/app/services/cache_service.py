import json
import logging
import uuid

import redis


logger = logging.getLogger(__name__)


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
            logger.warning(
                "Redis prompt cache read failed",
                extra={
                    "action": "cache_get",
                    "project_id": str(project_id),
                    "cache_scope": "prompt",
                },
                exc_info=True,
            )
            return None
        if not raw:
            logger.debug(
                "Prompt cache miss",
                extra={
                    "action": "cache_get",
                    "project_id": str(project_id),
                    "cache_scope": "prompt",
                    "cache_status": "miss",
                },
            )
            return None
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning(
                "Prompt cache entry contains invalid JSON",
                extra={
                    "action": "cache_get",
                    "project_id": str(project_id),
                    "cache_scope": "prompt",
                    "cache_status": "invalid",
                },
            )
            return None
        logger.debug(
            "Prompt cache hit",
            extra={
                "action": "cache_get",
                "project_id": str(project_id),
                "cache_scope": "prompt",
                "cache_status": "hit",
            },
        )
        return payload

    def set_prompt(self, project_id: uuid.UUID, payload: dict) -> None:
        try:
            self.client.setex(
                self.prompt_key(project_id),
                self.PROMPT_TTL_SECONDS,
                json.dumps(payload),
            )
        except redis.RedisError:
            logger.warning(
                "Redis prompt cache write failed",
                extra={
                    "action": "cache_set",
                    "project_id": str(project_id),
                    "cache_scope": "prompt",
                },
                exc_info=True,
            )
            return
        logger.debug(
            "Prompt cache updated",
            extra={
                "action": "cache_set",
                "project_id": str(project_id),
                "cache_scope": "prompt",
            },
        )

    def invalidate_prompt(self, project_id: uuid.UUID) -> None:
        try:
            self.client.delete(self.prompt_key(project_id))
        except redis.RedisError:
            logger.warning(
                "Redis prompt cache invalidation failed",
                extra={
                    "action": "cache_invalidate",
                    "project_id": str(project_id),
                    "cache_scope": "prompt",
                },
                exc_info=True,
            )
            return
        logger.debug(
            "Prompt cache invalidated",
            extra={
                "action": "cache_invalidate",
                "project_id": str(project_id),
                "cache_scope": "prompt",
            },
        )

    def get_project_files(self, project_id: uuid.UUID) -> list[dict] | None:
        try:
            raw = self.client.get(self.files_key(project_id))
        except redis.RedisError:
            logger.warning(
                "Redis project files cache read failed",
                extra={
                    "action": "cache_get",
                    "project_id": str(project_id),
                    "cache_scope": "project_files",
                },
                exc_info=True,
            )
            return None
        if not raw:
            logger.debug(
                "Project files cache miss",
                extra={
                    "action": "cache_get",
                    "project_id": str(project_id),
                    "cache_scope": "project_files",
                    "cache_status": "miss",
                },
            )
            return None
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning(
                "Project files cache entry contains invalid JSON",
                extra={
                    "action": "cache_get",
                    "project_id": str(project_id),
                    "cache_scope": "project_files",
                    "cache_status": "invalid",
                },
            )
            return None
        if isinstance(payload, list):
            logger.debug(
                "Project files cache hit",
                extra={
                    "action": "cache_get",
                    "project_id": str(project_id),
                    "cache_scope": "project_files",
                    "cache_status": "hit",
                    "file_count": len(payload),
                },
            )
            return payload
        logger.warning(
            "Project files cache entry has unexpected type",
            extra={
                "action": "cache_get",
                "project_id": str(project_id),
                "cache_scope": "project_files",
                "cache_status": "invalid",
            },
        )
        return None

    def set_project_files(self, project_id: uuid.UUID, items: list[dict]) -> None:
        try:
            self.client.setex(
                self.files_key(project_id),
                self.FILES_TTL_SECONDS,
                json.dumps(items),
            )
        except redis.RedisError:
            logger.warning(
                "Redis project files cache write failed",
                extra={
                    "action": "cache_set",
                    "project_id": str(project_id),
                    "cache_scope": "project_files",
                },
                exc_info=True,
            )
            return
        logger.debug(
            "Project files cache updated",
            extra={
                "action": "cache_set",
                "project_id": str(project_id),
                "cache_scope": "project_files",
                "file_count": len(items),
            },
        )

    def invalidate_project_files(self, project_id: uuid.UUID) -> None:
        try:
            self.client.delete(self.files_key(project_id))
        except redis.RedisError:
            logger.warning(
                "Redis project files cache invalidation failed",
                extra={
                    "action": "cache_invalidate",
                    "project_id": str(project_id),
                    "cache_scope": "project_files",
                },
                exc_info=True,
            )
            return
        logger.debug(
            "Project files cache invalidated",
            extra={
                "action": "cache_invalidate",
                "project_id": str(project_id),
                "cache_scope": "project_files",
            },
        )

    def get_conversation_files(self, conversation_id: uuid.UUID) -> list[dict] | None:
        try:
            raw = self.client.get(self.conversation_files_key(conversation_id))
        except redis.RedisError:
            logger.warning(
                "Redis conversation files cache read failed",
                extra={
                    "action": "cache_get",
                    "conversation_id": str(conversation_id),
                    "cache_scope": "conversation_files",
                },
                exc_info=True,
            )
            return None
        if not raw:
            logger.debug(
                "Conversation files cache miss",
                extra={
                    "action": "cache_get",
                    "conversation_id": str(conversation_id),
                    "cache_scope": "conversation_files",
                    "cache_status": "miss",
                },
            )
            return None
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning(
                "Conversation files cache entry contains invalid JSON",
                extra={
                    "action": "cache_get",
                    "conversation_id": str(conversation_id),
                    "cache_scope": "conversation_files",
                    "cache_status": "invalid",
                },
            )
            return None
        if isinstance(payload, list):
            logger.debug(
                "Conversation files cache hit",
                extra={
                    "action": "cache_get",
                    "conversation_id": str(conversation_id),
                    "cache_scope": "conversation_files",
                    "cache_status": "hit",
                    "file_count": len(payload),
                },
            )
            return payload
        logger.warning(
            "Conversation files cache entry has unexpected type",
            extra={
                "action": "cache_get",
                "conversation_id": str(conversation_id),
                "cache_scope": "conversation_files",
                "cache_status": "invalid",
            },
        )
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
            logger.warning(
                "Redis conversation files cache write failed",
                extra={
                    "action": "cache_set",
                    "conversation_id": str(conversation_id),
                    "cache_scope": "conversation_files",
                },
                exc_info=True,
            )
            return
        logger.debug(
            "Conversation files cache updated",
            extra={
                "action": "cache_set",
                "conversation_id": str(conversation_id),
                "cache_scope": "conversation_files",
                "file_count": len(items),
            },
        )

    def invalidate_conversation_files(self, conversation_id: uuid.UUID) -> None:
        try:
            self.client.delete(self.conversation_files_key(conversation_id))
        except redis.RedisError:
            logger.warning(
                "Redis conversation files cache invalidation failed",
                extra={
                    "action": "cache_invalidate",
                    "conversation_id": str(conversation_id),
                    "cache_scope": "conversation_files",
                },
                exc_info=True,
            )
            return
        logger.debug(
            "Conversation files cache invalidated",
            extra={
                "action": "cache_invalidate",
                "conversation_id": str(conversation_id),
                "cache_scope": "conversation_files",
            },
        )
