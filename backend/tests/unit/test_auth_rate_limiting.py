from unittest.mock import MagicMock

import pytest
from fastapi import Request, Response

from app.api.endpoints import auth
from app.core.exceptions import RateLimitError
from app.schemas.auth import LoginRequest, RegisterRequest


def _request() -> Request:
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/",
            "headers": [],
            "client": ("203.0.113.10", 50000),
        }
    )


def test_register_is_rate_limited_before_account_creation() -> None:
    auth_service = MagicMock()
    rate_limiter = MagicMock()
    rate_limiter.check_register.side_effect = RateLimitError(retry_after=30)

    with pytest.raises(RateLimitError):
        auth.register(
            RegisterRequest(
                name="Test User",
                email="test@example.com",
                password="password123",
            ),
            Response(),
            _request(),
            auth_service,
            rate_limiter,
        )

    rate_limiter.check_register.assert_called_once_with("203.0.113.10")
    auth_service.register.assert_not_called()


def test_login_is_rate_limited_before_password_verification() -> None:
    auth_service = MagicMock()
    rate_limiter = MagicMock()
    rate_limiter.check_login.side_effect = RateLimitError(retry_after=30)

    with pytest.raises(RateLimitError):
        auth.login(
            LoginRequest(email="test@example.com", password="password123"),
            Response(),
            _request(),
            auth_service,
            rate_limiter,
        )

    rate_limiter.check_login.assert_called_once_with("203.0.113.10")
    auth_service.login.assert_not_called()


def test_refresh_is_rate_limited_before_cookie_processing() -> None:
    auth_service = MagicMock()
    rate_limiter = MagicMock()
    rate_limiter.check_refresh.side_effect = RateLimitError(retry_after=30)

    with pytest.raises(RateLimitError):
        auth.refresh(
            _request(),
            Response(),
            auth_service,
            rate_limiter,
        )

    rate_limiter.check_refresh.assert_called_once_with("203.0.113.10")
    auth_service.refresh.assert_not_called()
