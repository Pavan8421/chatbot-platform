from __future__ import annotations

from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.core.exceptions import ProviderError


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
        timeout_seconds: float | None = None,
    ):
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.base_url = (base_url or settings.openai_base_url).rstrip("/")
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
            raise ProviderError("OpenAI API key is not configured")

        headers = {"Authorization": f"Bearer {self.api_key}"}
        files = {
            "file": (filename, content, mime_type or "application/octet-stream"),
        }
        data = {"purpose": purpose}

        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(
                    f"{self.base_url}/files",
                    headers=headers,
                    data=data,
                    files=files,
                )
        except httpx.TimeoutException as exc:
            raise ProviderError("OpenAI file upload timed out") from exc
        except httpx.HTTPError as exc:
            raise ProviderError("OpenAI file upload failed") from exc

        if response.status_code >= 400:
            raise ProviderError(f"OpenAI file upload error: {_safe_error_detail(response)}")

        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderError("OpenAI returned invalid JSON for file upload") from exc

        file_id = payload.get("id")
        if not file_id:
            raise ProviderError("OpenAI file upload missing id")

        return UploadedProviderFile(
            id=str(file_id),
            filename=str(payload.get("filename") or filename),
            bytes=int(payload.get("bytes") or len(content)),
            purpose=str(payload.get("purpose") or purpose),
        )

    def delete(self, provider_file_id: str) -> None:
        if not self.api_key:
            raise ProviderError("OpenAI API key is not configured")

        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.delete(
                    f"{self.base_url}/files/{provider_file_id}",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
        except httpx.TimeoutException as exc:
            raise ProviderError("OpenAI file delete timed out") from exc
        except httpx.HTTPError as exc:
            raise ProviderError("OpenAI file delete failed") from exc

        # 404 means already gone — treat as success for best-effort cleanup.
        if response.status_code in (200, 204, 404):
            return
        if response.status_code >= 400:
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
