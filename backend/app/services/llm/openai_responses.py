from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
import random
import time
import uuid

import httpx

from app.core.config import get_settings
from app.core.exceptions import ProviderError
from app.services.llm.base import LLMMessage, LLMProvider, LLMResult
from app.services.llm.retry import calculate_retry_delay, is_retryable_response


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
        max_retries: int | None = None,
        retry_base_delay_seconds: float | None = None,
        retry_max_delay_seconds: float | None = None,
        retry_total_timeout_seconds: float | None = None,
        sleep_func: Callable[[float], None] | None = None,
        random_func: Callable[[], float] | None = None,
        monotonic_func: Callable[[], float] | None = None,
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
        self.max_retries = (
            max_retries
            if max_retries is not None
            else settings.openai_max_retries
        )
        self.retry_base_delay_seconds = (
            retry_base_delay_seconds
            if retry_base_delay_seconds is not None
            else settings.openai_retry_base_delay_seconds
        )
        self.retry_max_delay_seconds = (
            retry_max_delay_seconds
            if retry_max_delay_seconds is not None
            else settings.openai_retry_max_delay_seconds
        )
        self.retry_total_timeout_seconds = (
            retry_total_timeout_seconds
            if retry_total_timeout_seconds is not None
            else settings.openai_retry_total_timeout_seconds
        )
        self.sleep_func = sleep_func
        self.random_func = random_func or random.random
        self.monotonic_func = monotonic_func or time.monotonic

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
                "max_attempts": self.max_retries + 1,
            },
        )
        response = self._post_with_retries(
            payload=payload,
            model=model,
            started_at=started_at,
        )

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

    def _post_with_retries(
        self,
        *,
        payload: dict,
        model: str,
        started_at: float,
    ) -> httpx.Response:
        async def run_with_deadline() -> httpx.Response:
            return await asyncio.wait_for(
                self._post_with_retries_async(
                    payload=payload,
                    model=model,
                    started_at=started_at,
                ),
                timeout=self.retry_total_timeout_seconds,
            )

        try:
            return asyncio.run(run_with_deadline())
        except TimeoutError as exc:
            self._log_transport_failure(
                message="OpenAI response retry budget exhausted",
                model=model,
                started_at=started_at,
                attempt_number=self.max_retries + 1,
                max_attempts=self.max_retries + 1,
                error_type="RetryBudgetExceeded",
            )
            raise ProviderError("OpenAI request timed out") from exc

    async def _post_with_retries_async(
        self,
        *,
        payload: dict,
        model: str,
        started_at: float,
    ) -> httpx.Response:
        timeout = httpx.Timeout(
            self.timeout_seconds,
            connect=self.connect_timeout_seconds,
        )
        max_attempts = self.max_retries + 1
        deadline = self.monotonic_func() + self.retry_total_timeout_seconds
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Idempotency-Key": str(uuid.uuid4()),
        }

        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt_index in range(max_attempts):
                attempt_number = attempt_index + 1
                remaining = deadline - self.monotonic_func()
                if remaining <= 0:
                    self._log_transport_failure(
                        message="OpenAI response retry budget exhausted",
                        model=model,
                        started_at=started_at,
                        attempt_number=attempt_number,
                        max_attempts=max_attempts,
                        error_type="RetryBudgetExceeded",
                    )
                    raise ProviderError("OpenAI request timed out")
                attempt_timeout = self._attempt_timeout(remaining)
                try:
                    response = await client.post(
                        f"{self.base_url}/responses",
                        headers=headers,
                        json=payload,
                        timeout=attempt_timeout,
                    )
                except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                    if (
                        attempt_number < max_attempts
                        and await self._wait_before_retry(
                            retry_index=attempt_index,
                            attempt_number=attempt_number,
                            max_attempts=max_attempts,
                            model=model,
                            deadline=deadline,
                            error_type=type(exc).__name__,
                        )
                    ):
                        continue
                    self._log_transport_failure(
                        message="OpenAI response connection failed",
                        model=model,
                        started_at=started_at,
                        attempt_number=attempt_number,
                        max_attempts=max_attempts,
                        error_type=type(exc).__name__,
                    )
                    raise ProviderError("OpenAI request failed") from exc
                except httpx.TimeoutException as exc:
                    self._log_transport_failure(
                        message="OpenAI response request timed out",
                        model=model,
                        started_at=started_at,
                        attempt_number=attempt_number,
                        max_attempts=max_attempts,
                        error_type=type(exc).__name__,
                    )
                    raise ProviderError("OpenAI request timed out") from exc
                except httpx.HTTPError as exc:
                    self._log_transport_failure(
                        message="OpenAI response transport failed",
                        model=model,
                        started_at=started_at,
                        attempt_number=attempt_number,
                        max_attempts=max_attempts,
                        error_type=type(exc).__name__,
                    )
                    raise ProviderError("OpenAI request failed") from exc

                if is_retryable_response(response) and attempt_number < max_attempts:
                    if await self._wait_before_retry(
                        retry_index=attempt_index,
                        attempt_number=attempt_number,
                        max_attempts=max_attempts,
                        model=model,
                        deadline=deadline,
                        response=response,
                    ):
                        continue
                return response

        raise RuntimeError("OpenAI retry loop completed without a response")

    def _attempt_timeout(self, remaining: float) -> httpx.Timeout:
        budget = min(self.timeout_seconds, remaining)
        return httpx.Timeout(
            budget,
            connect=min(self.connect_timeout_seconds, budget),
        )

    async def _wait_before_retry(
        self,
        *,
        retry_index: int,
        attempt_number: int,
        max_attempts: int,
        model: str,
        deadline: float,
        response: httpx.Response | None = None,
        error_type: str | None = None,
    ) -> bool:
        delay = calculate_retry_delay(
            retry_index=retry_index,
            base_delay_seconds=self.retry_base_delay_seconds,
            max_delay_seconds=self.retry_max_delay_seconds,
            random_value=self.random_func(),
            response=response,
        )
        remaining = deadline - self.monotonic_func()
        if delay >= remaining:
            logger.warning(
                "OpenAI response retry skipped because budget is insufficient",
                extra={
                    "action": "response_generate",
                    "provider": "openai",
                    "model": model,
                    "status_code": (
                        response.status_code
                        if response is not None
                        else None
                    ),
                    "error_type": error_type,
                    "retry_attempt": attempt_number + 1,
                    "max_attempts": max_attempts,
                    "retry_delay_ms": round(delay * 1000),
                },
            )
            return False
        logger.warning(
            "OpenAI response retry scheduled",
            extra={
                "action": "response_generate",
                "provider": "openai",
                "model": model,
                "status_code": (
                    response.status_code
                    if response is not None
                    else None
                ),
                "error_type": error_type,
                "retry_attempt": attempt_number + 1,
                "max_attempts": max_attempts,
                "retry_delay_ms": round(delay * 1000),
            },
        )
        if self.sleep_func is not None:
            self.sleep_func(delay)
        else:
            await asyncio.sleep(delay)
        return True

    @staticmethod
    def _log_transport_failure(
        *,
        message: str,
        model: str,
        started_at: float,
        attempt_number: int,
        max_attempts: int,
        error_type: str,
    ) -> None:
        logger.warning(
            message,
            extra={
                "action": "response_generate",
                "provider": "openai",
                "model": model,
                "duration_ms": round(
                    (time.perf_counter() - started_at) * 1000,
                    2,
                ),
                "error_type": error_type,
                "retry_attempt": attempt_number,
                "max_attempts": max_attempts,
            },
        )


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
