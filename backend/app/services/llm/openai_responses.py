from __future__ import annotations

import logging
import time

import httpx

from app.core.config import get_settings
from app.core.exceptions import ProviderError
from app.services.llm.base import LLMMessage, LLMProvider, LLMResult


logger = logging.getLogger(__name__)


class OpenAIResponsesProvider(LLMProvider):
    """OpenAI Responses API client (httpx)."""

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

    def generate(
        self,
        *,
        messages: list[LLMMessage],
        model: str,
        temperature: float,
        system_prompt: str = "",
        file_ids: list[str] | None = None,
    ) -> LLMResult:
        if not self.api_key:
            logger.error(
                "OpenAI response request blocked because API key is not configured",
                extra={"action": "response_generate", "provider": "openai"},
            )
            raise ProviderError("OpenAI API key is not configured")

        input_items: list[dict] = []
        if system_prompt.strip():
            input_items.append({"role": "system", "content": system_prompt})

        last_index = len(messages) - 1
        for index, message in enumerate(messages):
            attach_files = (
                bool(file_ids)
                and index == last_index
                and message.role == "user"
            )
            if attach_files:
                content: list[dict] = [
                    {"type": "input_file", "file_id": file_id}
                    for file_id in file_ids or []
                ]
                content.append({"type": "input_text", "text": message.content})
                input_items.append({"role": "user", "content": content})
            else:
                input_items.append({"role": message.role, "content": message.content})

        payload = {
            "model": model,
            "temperature": temperature,
            "input": input_items,
        }

        started_at = time.perf_counter()
        logger.info(
            "OpenAI response request started",
            extra={
                "action": "response_generate",
                "provider": "openai",
                "model": model,
                "message_count": len(messages),
                "file_count": len(file_ids or []),
            },
        )
        try:
            timeout = httpx.Timeout(
                self.timeout_seconds,
                connect=self.connect_timeout_seconds,
            )
            with httpx.Client(timeout=timeout) as client:
                response = client.post(
                    f"{self.base_url}/responses",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            logger.warning(
                "OpenAI response request timed out",
                extra={
                    "action": "response_generate",
                    "provider": "openai",
                    "model": model,
                    "duration_ms": round(
                        (time.perf_counter() - started_at) * 1000,
                        2,
                    ),
                },
                exc_info=True,
            )
            raise ProviderError("OpenAI request timed out") from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "OpenAI response transport failed",
                extra={
                    "action": "response_generate",
                    "provider": "openai",
                    "model": model,
                    "duration_ms": round(
                        (time.perf_counter() - started_at) * 1000,
                        2,
                    ),
                },
                exc_info=True,
            )
            raise ProviderError("OpenAI request failed") from exc

        if response.status_code == 429:
            logger.warning(
                "OpenAI response request was rate limited",
                extra={
                    "action": "response_generate",
                    "provider": "openai",
                    "model": model,
                    "status_code": response.status_code,
                },
            )
            raise ProviderError("OpenAI rate limited", code="provider_rate_limited")
        if response.status_code >= 400:
            logger.warning(
                "OpenAI response request returned an error",
                extra={
                    "action": "response_generate",
                    "provider": "openai",
                    "model": model,
                    "status_code": response.status_code,
                },
            )
            detail = _safe_error_detail(response)
            raise ProviderError(f"OpenAI error: {detail}")

        try:
            data = response.json()
        except ValueError as exc:
            logger.warning(
                "OpenAI response request returned invalid JSON",
                extra={
                    "action": "response_generate",
                    "provider": "openai",
                    "model": model,
                    "status_code": response.status_code,
                },
            )
            raise ProviderError("OpenAI returned invalid JSON") from exc

        content = _extract_output_text(data)
        if not content:
            logger.warning(
                "OpenAI response request returned empty output",
                extra={
                    "action": "response_generate",
                    "provider": "openai",
                    "model": model,
                    "status_code": response.status_code,
                },
            )
            raise ProviderError("OpenAI returned an empty response")

        usage = data.get("usage") or {}
        token_usage = usage.get("total_tokens")
        if token_usage is None:
            input_tokens = usage.get("input_tokens") or 0
            output_tokens = usage.get("output_tokens") or 0
            if input_tokens or output_tokens:
                token_usage = int(input_tokens) + int(output_tokens)

        logger.info(
            "OpenAI response request completed",
            extra={
                "action": "response_generate",
                "provider": "openai",
                "model": model,
                "status_code": response.status_code,
                "token_usage": token_usage,
                "duration_ms": round(
                    (time.perf_counter() - started_at) * 1000,
                    2,
                ),
            },
        )
        return LLMResult(content=content, token_usage=token_usage)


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


def _extract_output_text(data: dict) -> str:
    """Pull assistant text from Responses API payload variants."""
    output_text = data.get("output_text")
    if isinstance(output_text, str) and output_text.strip():
        return output_text.strip()

    chunks: list[str] = []
    for item in data.get("output") or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") not in (None, "message"):
            continue
        for part in item.get("content") or []:
            if not isinstance(part, dict):
                continue
            if part.get("type") in ("output_text", "text") and part.get("text"):
                chunks.append(str(part["text"]))

    return "\n".join(chunks).strip()
