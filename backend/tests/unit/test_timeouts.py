from unittest.mock import AsyncMock, MagicMock

from app.core.config import Settings
from app.db import redis as redis_module
from app.db import session as session_module
from app.services.llm import openai_responses
from app.services.llm.base import LLMMessage


def test_database_engine_receives_connect_pool_and_statement_timeouts(
    monkeypatch,
) -> None:
    create_engine = MagicMock(return_value=MagicMock())
    monkeypatch.setattr(session_module, "create_engine", create_engine)
    settings = Settings(
        database_connect_timeout_seconds=3,
        database_pool_timeout_seconds=4.5,
        database_statement_timeout_ms=12_000,
    )

    session_module.create_db_engine(settings)

    _, kwargs = create_engine.call_args
    assert kwargs["pool_timeout"] == 4.5
    assert kwargs["connect_args"] == {
        "connect_timeout": 3,
        "options": "-c statement_timeout=12000",
    }


def test_redis_client_receives_connect_and_socket_timeouts(monkeypatch) -> None:
    from_url = MagicMock(return_value=MagicMock())
    monkeypatch.setattr(redis_module.redis.Redis, "from_url", from_url)
    settings = Settings(
        redis_connect_timeout_seconds=1.5,
        redis_socket_timeout_seconds=2.5,
    )

    redis_module.create_redis_client(settings)

    _, kwargs = from_url.call_args
    assert kwargs["socket_connect_timeout"] == 1.5
    assert kwargs["socket_timeout"] == 2.5
    assert kwargs["retry_on_timeout"] is False


def test_openai_client_uses_separate_connect_and_operation_timeouts(
    monkeypatch,
) -> None:
    response = MagicMock(status_code=200)
    response.json.return_value = {
        "output_text": "Hello",
        "usage": {"total_tokens": 3},
    }
    http_client = MagicMock()
    http_client.post = AsyncMock(return_value=response)
    context_manager = MagicMock()
    context_manager.__aenter__ = AsyncMock(return_value=http_client)
    context_manager.__aexit__ = AsyncMock(return_value=None)
    client_factory = MagicMock(return_value=context_manager)
    monkeypatch.setattr(openai_responses.httpx, "AsyncClient", client_factory)
    provider = openai_responses.OpenAIResponsesProvider(
        api_key="test-key",
        connect_timeout_seconds=2,
        timeout_seconds=10,
    )

    provider.generate(
        messages=[LLMMessage(role="user", content="Hello")],
        model="test-model",
        temperature=0.7,
    )

    timeout = client_factory.call_args.kwargs["timeout"]
    assert timeout.connect == 2
    assert timeout.read == 10
    assert timeout.write == 10
    assert timeout.pool == 10
