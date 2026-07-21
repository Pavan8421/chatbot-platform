import uuid
from unittest.mock import MagicMock

import redis
import pytest

from app.core.exceptions import RateLimitError
from app.services import rate_limit_service as rate_limit_module
from app.services.rate_limit_service import FIXED_WINDOW_SCRIPT, RateLimitService


@pytest.fixture
def settings():
    return MagicMock(
        auth_login_rate_limit=5,
        auth_login_rate_window_seconds=60,
        auth_register_rate_limit=3,
        auth_register_rate_window_seconds=300,
        auth_refresh_rate_limit=10,
        auth_refresh_rate_window_seconds=60,
        chat_rate_limit=30,
        chat_rate_window_seconds=60,
        upload_rate_limit=20,
        upload_rate_window_seconds=60,
        jwt_secret_key="test-rate-limit-secret",
    )


@pytest.fixture
def client():
    return MagicMock()


@pytest.fixture
def service(client, settings, monkeypatch):
    monkeypatch.setattr(rate_limit_module, "get_settings", lambda: settings)
    return RateLimitService(client)


def test_login_limit_uses_atomic_counter_and_hashed_ip(service, client) -> None:
    client.eval.return_value = [1, 60_000]

    service.check_login("203.0.113.10")

    script, key_count, key, window = client.eval.call_args.args
    assert script == FIXED_WINDOW_SCRIPT
    assert key_count == 1
    assert key.startswith("rl:auth:login:ip:")
    assert "203.0.113.10" not in key
    assert window == 60_000


def test_login_limit_returns_remaining_window(service, client) -> None:
    client.eval.return_value = [6, 42_000]

    with pytest.raises(RateLimitError) as exc_info:
        service.check_login("203.0.113.10")

    assert exc_info.value.retry_after == 42


def test_expiring_counter_returns_minimum_retry_after(service, client) -> None:
    client.eval.return_value = [6, 0]

    with pytest.raises(RateLimitError) as exc_info:
        service.check_login("203.0.113.10")

    assert exc_info.value.retry_after == 1


@pytest.mark.parametrize(
    ("method_name", "expected_action", "expected_window"),
    [
        ("check_register", "register", 300),
        ("check_refresh", "refresh", 60),
    ],
)
def test_other_auth_limits_have_independent_keys(
    service,
    client,
    method_name,
    expected_action,
    expected_window,
) -> None:
    client.eval.return_value = [1, expected_window * 1000]

    getattr(service, method_name)("203.0.113.10")

    key = client.eval.call_args.args[2]
    assert key.startswith(f"rl:auth:{expected_action}:ip:")
    assert client.eval.call_args.args[3] == expected_window * 1000


def test_rate_limit_fails_open_when_redis_is_unavailable(service, client) -> None:
    client.eval.side_effect = redis.RedisError("unavailable")

    service.check_login("203.0.113.10")


def test_existing_user_rate_limits_use_atomic_counter(service, client) -> None:
    user_id = uuid.uuid4()
    client.eval.return_value = [1, 60_000]

    service.check_chat(user_id)

    assert client.eval.call_args.args[2] == f"rl:chat:{user_id}"
