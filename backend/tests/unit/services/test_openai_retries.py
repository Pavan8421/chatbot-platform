import asyncio
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.core.exceptions import ProviderError
from app.services.llm import openai_responses
from app.services.llm.base import LLMMessage


def _response(
    status_code: int,
    *,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    payload = (
        {"output_text": "Hello", "usage": {"total_tokens": 3}}
        if status_code < 400
        else {"error": {"message": "provider failure"}}
    )
    return httpx.Response(
        status_code,
        headers=headers,
        json=payload,
        request=httpx.Request("POST", "https://api.openai.com/v1/responses"),
    )


def _provider(
    monkeypatch,
    side_effect,
    *,
    max_retries: int = 2,
    total_timeout_seconds: float = 65,
    operation_timeout_seconds: float = 10,
    monotonic_func=None,
):
    http_client = MagicMock()
    http_client.post = AsyncMock(side_effect=side_effect)
    context_manager = MagicMock()
    context_manager.__aenter__ = AsyncMock(return_value=http_client)
    context_manager.__aexit__ = AsyncMock(return_value=None)
    client_factory = MagicMock(return_value=context_manager)
    monkeypatch.setattr(openai_responses.httpx, "AsyncClient", client_factory)
    sleep = MagicMock()
    provider = openai_responses.OpenAIResponsesProvider(
        api_key="test-key",
        connect_timeout_seconds=2,
        timeout_seconds=operation_timeout_seconds,
        max_retries=max_retries,
        retry_base_delay_seconds=0.5,
        retry_max_delay_seconds=5,
        retry_total_timeout_seconds=total_timeout_seconds,
        sleep_func=sleep,
        random_func=lambda: 0,
        monotonic_func=monotonic_func,
    )
    return provider, http_client, sleep


def _generate(provider):
    return provider.generate(
        messages=[LLMMessage(role="user", content="Hello")],
        model="test-model",
        temperature=0.7,
    )


def test_retries_rate_limit_then_succeeds_and_reuses_idempotency_key(
    monkeypatch,
) -> None:
    provider, client, sleep = _provider(
        monkeypatch,
        [_response(429, headers={"Retry-After": "2"}), _response(200)],
    )

    result = _generate(provider)

    assert result.content == "Hello"
    assert client.post.call_count == 2
    sleep.assert_called_once_with(2)
    first_headers = client.post.call_args_list[0].kwargs["headers"]
    second_headers = client.post.call_args_list[1].kwargs["headers"]
    assert first_headers["Idempotency-Key"] == second_headers["Idempotency-Key"]
    assert (
        client.post.call_args_list[0].kwargs["json"]
        == client.post.call_args_list[1].kwargs["json"]
    )


def test_retries_transient_server_error_with_jittered_delay(monkeypatch) -> None:
    provider, client, sleep = _provider(
        monkeypatch,
        [_response(503), _response(200)],
    )

    _generate(provider)

    assert client.post.call_count == 2
    sleep.assert_called_once_with(0.25)


def test_retry_after_is_respected(monkeypatch) -> None:
    provider, _, sleep = _provider(
        monkeypatch,
        [_response(429, headers={"Retry-After": "30"}), _response(200)],
    )

    _generate(provider)

    sleep.assert_called_once_with(30)


def test_retry_after_beyond_total_budget_is_not_retried(monkeypatch) -> None:
    provider, client, sleep = _provider(
        monkeypatch,
        [_response(429, headers={"Retry-After": "70"}), _response(200)],
    )

    with pytest.raises(ProviderError):
        _generate(provider)

    client.post.assert_called_once()
    sleep.assert_not_called()


def test_non_finite_retry_after_falls_back_to_backoff(monkeypatch) -> None:
    provider, _, sleep = _provider(
        monkeypatch,
        [_response(429, headers={"Retry-After": "Infinity"}), _response(200)],
    )

    _generate(provider)

    sleep.assert_called_once_with(0.25)


def test_stops_after_maximum_retries(monkeypatch) -> None:
    provider, client, sleep = _provider(
        monkeypatch,
        [_response(503), _response(503), _response(503)],
    )

    with pytest.raises(ProviderError):
        _generate(provider)

    assert client.post.call_count == 3
    assert sleep.call_count == 2


def test_non_retryable_response_is_not_retried(monkeypatch) -> None:
    provider, client, sleep = _provider(monkeypatch, [_response(400)])

    with pytest.raises(ProviderError):
        _generate(provider)

    client.post.assert_called_once()
    sleep.assert_not_called()


def test_connect_timeout_is_retried(monkeypatch) -> None:
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    provider, client, sleep = _provider(
        monkeypatch,
        [httpx.ConnectTimeout("connect timeout", request=request), _response(200)],
    )

    _generate(provider)

    assert client.post.call_count == 2
    sleep.assert_called_once_with(0.25)


def test_read_timeout_is_not_retried(monkeypatch) -> None:
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    provider, client, sleep = _provider(
        monkeypatch,
        [httpx.ReadTimeout("read timeout", request=request)],
    )

    with pytest.raises(ProviderError, match="timed out"):
        _generate(provider)

    client.post.assert_called_once()
    sleep.assert_not_called()


@pytest.mark.parametrize("status_code", [408, 409, 500, 502, 503, 504])
def test_documented_transient_statuses_are_retried(
    monkeypatch,
    status_code,
) -> None:
    provider, client, _ = _provider(
        monkeypatch,
        [_response(status_code), _response(200)],
    )

    _generate(provider)

    assert client.post.call_count == 2


def test_server_can_disable_retry(monkeypatch) -> None:
    provider, client, sleep = _provider(
        monkeypatch,
        [
            _response(503, headers={"x-should-retry": "false"}),
            _response(200),
        ],
    )

    with pytest.raises(ProviderError):
        _generate(provider)

    client.post.assert_called_once()
    sleep.assert_not_called()


def test_retry_directive_is_ignored_for_successful_response(monkeypatch) -> None:
    provider, client, sleep = _provider(
        monkeypatch,
        [_response(200, headers={"x-should-retry": "true"})],
    )

    result = _generate(provider)

    assert result.content == "Hello"
    client.post.assert_called_once()
    sleep.assert_not_called()


def test_zero_retries_disables_retry_loop(monkeypatch) -> None:
    provider, client, sleep = _provider(
        monkeypatch,
        [_response(503)],
        max_retries=0,
    )

    with pytest.raises(ProviderError):
        _generate(provider)

    client.post.assert_called_once()
    sleep.assert_not_called()


def test_attempt_timeout_is_capped_by_remaining_total_budget(monkeypatch) -> None:
    monotonic = MagicMock(side_effect=[0, 10])
    provider, client, _ = _provider(
        monkeypatch,
        [_response(200)],
        total_timeout_seconds=65,
        operation_timeout_seconds=100,
        monotonic_func=monotonic,
    )

    _generate(provider)

    timeout = client.post.call_args.kwargs["timeout"]
    assert timeout.connect == 2
    assert timeout.pool == 55
    assert timeout.write == 55
    assert timeout.read == 55


def test_total_budget_cancels_in_flight_request(monkeypatch) -> None:
    async def slow_request(*args, **kwargs):
        await asyncio.sleep(1)
        return _response(200)

    provider, client, _ = _provider(
        monkeypatch,
        slow_request,
        total_timeout_seconds=0.01,
    )

    with pytest.raises(ProviderError, match="timed out"):
        _generate(provider)

    client.post.assert_awaited_once()
