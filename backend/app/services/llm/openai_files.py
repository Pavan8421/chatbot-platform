from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.core.exceptions import ProviderError


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class UploadedProviderFile:
    id: str
    filename: str
    bytes: int
    purpose: str


class OpenAIFilesClient:
    """OpenAI Files API client (upload / delete)."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        connect_timeout_seconds: float | None = None,
        timeout_seconds: float | None = None,
    ):
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.base_url = (base_url or settings.openai_base_url).rstrip("/")
        self.connect_timeout_seconds = (
            connect_timeout_seconds
            if connect_timeout_seconds is not None
            else settings.openai_connect_timeout_seconds
        )
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.openai_timeout_seconds
        )

    def upload(
        self,
        *,
        content: bytes,
        filename: str,
        mime_type: str | None = None,
        purpose: str = "user_data",
    ) -> UploadedProviderFile:
        if not self.api_key:
            logger.error(
                "OpenAI file upload blocked because API key is not configured",
                extra={"action": "file_upload", "provider": "openai"},
            )
            raise ProviderError("OpenAI API key is not configured")

        headers = {"Authorization": f"Bearer {self.api_key}"}
        files = {
            "file": (filename, content, mime_type or "application/octet-stream"),
        }
        data = {"purpose": purpose}

        started_at = time.perf_counter()
        logger.info(
            "OpenAI file upload started",
            extra={
                "action": "file_upload",
                "provider": "openai",
                "size_bytes": len(content),
            },
        )
        try:
            timeout = httpx.Timeout(
                self.timeout_seconds,
                connect=self.connect_timeout_seconds,
            )
            with httpx.Client(timeout=timeout) as client:
                response = client.post(
                    f"{self.base_url}/files",
                    headers=headers,
                    data=data,
                    files=files,
                )
        except httpx.TimeoutException as exc:
            logger.warning(
                "OpenAI file upload timed out",
                extra={
                    "action": "file_upload",
                    "provider": "openai",
                    "size_bytes": len(content),
                    "duration_ms": round(
                        (time.perf_counter() - started_at) * 1000,
                        2,
                    ),
                },
                exc_info=True,
            )
            raise ProviderError("OpenAI file upload timed out") from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "OpenAI file upload transport failed",
                extra={
                    "action": "file_upload",
                    "provider": "openai",
                    "size_bytes": len(content),
                    "duration_ms": round(
                        (time.perf_counter() - started_at) * 1000,
                        2,
                    ),
                },
                exc_info=True,
            )
            raise ProviderError("OpenAI file upload failed") from exc

        if response.status_code >= 400:
            logger.warning(
                "OpenAI file upload returned an error",
                extra={
                    "action": "file_upload",
                    "provider": "openai",
                    "status_code": response.status_code,
                    "size_bytes": len(content),
                },
            )
            raise ProviderError(f"OpenAI file upload error: {_safe_error_detail(response)}")

        try:
            payload = response.json()
        except ValueError as exc:
            logger.warning(
                "OpenAI file upload returned invalid JSON",
                extra={
                    "action": "file_upload",
                    "provider": "openai",
                    "status_code": response.status_code,
                },
            )
            raise ProviderError("OpenAI returned invalid JSON for file upload") from exc

        file_id = payload.get("id")
        if not file_id:
            logger.warning(
                "OpenAI file upload response was missing file ID",
                extra={
                    "action": "file_upload",
                    "provider": "openai",
                    "status_code": response.status_code,
                },
            )
            raise ProviderError("OpenAI file upload missing id")

        uploaded = UploadedProviderFile(
            id=str(file_id),
            filename=str(payload.get("filename") or filename),
            bytes=int(payload.get("bytes") or len(content)),
            purpose=str(payload.get("purpose") or purpose),
        )
        logger.info(
            "OpenAI file upload completed",
            extra={
                "action": "file_upload",
                "provider": "openai",
                "provider_file_id": uploaded.id,
                "status_code": response.status_code,
                "size_bytes": uploaded.bytes,
                "duration_ms": round(
                    (time.perf_counter() - started_at) * 1000,
                    2,
                ),
            },
        )
        return uploaded

    def delete(self, provider_file_id: str) -> None:
        if not self.api_key:
            logger.error(
                "OpenAI file deletion blocked because API key is not configured",
                extra={
                    "action": "file_delete",
                    "provider": "openai",
                    "provider_file_id": provider_file_id,
                },
            )
            raise ProviderError("OpenAI API key is not configured")

        started_at = time.perf_counter()
        logger.info(
            "OpenAI file deletion started",
            extra={
                "action": "file_delete",
                "provider": "openai",
                "provider_file_id": provider_file_id,
            },
        )
        try:
            timeout = httpx.Timeout(
                self.timeout_seconds,
                connect=self.connect_timeout_seconds,
            )
            with httpx.Client(timeout=timeout) as client:
                response = client.delete(
                    f"{self.base_url}/files/{provider_file_id}",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
        except httpx.TimeoutException as exc:
            logger.warning(
                "OpenAI file deletion timed out",
                extra={
                    "action": "file_delete",
                    "provider": "openai",
                    "provider_file_id": provider_file_id,
                    "duration_ms": round(
                        (time.perf_counter() - started_at) * 1000,
                        2,
                    ),
                },
                exc_info=True,
            )
            raise ProviderError("OpenAI file delete timed out") from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "OpenAI file deletion transport failed",
                extra={
                    "action": "file_delete",
                    "provider": "openai",
                    "provider_file_id": provider_file_id,
                    "duration_ms": round(
                        (time.perf_counter() - started_at) * 1000,
                        2,
                    ),
                },
                exc_info=True,
            )
            raise ProviderError("OpenAI file delete failed") from exc

        # 404 means already gone — treat as success for best-effort cleanup.
        if response.status_code in (200, 204, 404):
            logger.info(
                "OpenAI file deletion completed",
                extra={
                    "action": "file_delete",
                    "provider": "openai",
                    "provider_file_id": provider_file_id,
                    "status_code": response.status_code,
                    "duration_ms": round(
                        (time.perf_counter() - started_at) * 1000,
                        2,
                    ),
                },
            )
            return
        if response.status_code >= 400:
            logger.warning(
                "OpenAI file deletion returned an error",
                extra={
                    "action": "file_delete",
                    "provider": "openai",
                    "provider_file_id": provider_file_id,
                    "status_code": response.status_code,
                },
            )
            raise ProviderError(f"OpenAI file delete error: {_safe_error_detail(response)}")


def _safe_error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        text = (response.text or "").strip()
        return text[:200] or f"HTTP {response.status_code}"

    error = payload.get("error")
    if isinstance(error, dict) and error.get("message"):
        return str(error["message"])
    if isinstance(error, str):
        return error
    return f"HTTP {response.status_code}"
