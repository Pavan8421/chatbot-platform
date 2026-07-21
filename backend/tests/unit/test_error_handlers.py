import json
from unittest.mock import MagicMock

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, field_validator

from app.api.endpoints import health as health_endpoint
from app.core.error_handlers import register_error_handlers
from app.core.exceptions import ProviderError, RateLimitError, UnauthorizedError
from app.core.request_context import reset_request_id, set_request_id
from app.middleware.error_boundary import ErrorBoundaryMiddleware, _safe_traceback
from app.middleware.request_id import RequestIdMiddleware


class ValidationPayload(BaseModel):
    password: str = Field(min_length=8)


class CustomValidationPayload(BaseModel):
    value: str

    @field_validator("value")
    @classmethod
    def reject_value(cls, value: str) -> str:
        raise ValueError(f"Rejected sensitive value: {value}")


def _test_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(ErrorBoundaryMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://frontend.test"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestIdMiddleware)
    register_error_handlers(app)

    @app.get("/unauthorized")
    def unauthorized() -> None:
        raise UnauthorizedError("Not authenticated")

    @app.get("/provider-error")
    def provider_error() -> None:
        raise ProviderError("Upstream echoed sensitive detail")

    @app.get("/rate-limited")
    def rate_limited() -> None:
        raise RateLimitError(retry_after=42)

    @app.get("/unexpected-error")
    def unexpected_error() -> None:
        raise RuntimeError("Sensitive internal detail")

    @app.post("/validate")
    def validate(_: ValidationPayload) -> dict[str, bool]:
        return {"ok": True}

    @app.post("/validate-custom")
    def validate_custom(_: CustomValidationPayload) -> dict[str, bool]:
        return {"ok": True}

    return app


def test_app_error_uses_standard_contract_and_auth_header() -> None:
    with TestClient(_test_app()) as client:
        response = client.get(
            "/unauthorized",
            headers={"X-Request-ID": "request-401"},
        )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Not authenticated",
        "code": "unauthorized",
        "request_id": "request-401",
    }
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.headers["X-Request-ID"] == "request-401"


def test_validation_error_omits_submitted_value() -> None:
    with TestClient(_test_app()) as client:
        response = client.post(
            "/validate",
            json={"password": "secret"},
            headers={"X-Request-ID": "request-422"},
        )

    payload = response.json()
    assert response.status_code == 422
    assert payload["detail"] == "Request validation failed"
    assert payload["code"] == "validation_error"
    assert payload["request_id"] == "request-422"
    assert payload["errors"][0]["field"] == "password"
    assert "secret" not in response.text


def test_http_error_uses_standard_contract() -> None:
    with TestClient(_test_app()) as client:
        response = client.get(
            "/missing",
            headers={"X-Request-ID": "request-404"},
        )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Not Found",
        "code": "not_found",
        "request_id": "request-404",
    }


def test_provider_error_detail_is_sanitized() -> None:
    with TestClient(_test_app()) as client:
        response = client.get(
            "/provider-error",
            headers={"X-Request-ID": "request-503"},
        )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "AI provider is temporarily unavailable",
        "code": "provider_error",
        "request_id": "request-503",
    }
    assert "sensitive" not in response.text


def test_rate_limit_error_includes_retry_after_header() -> None:
    with TestClient(_test_app()) as client:
        response = client.get(
            "/rate-limited",
            headers={"X-Request-ID": "request-429"},
        )

    assert response.status_code == 429
    assert response.json() == {
        "detail": "Too many requests",
        "code": "rate_limited",
        "request_id": "request-429",
    }
    assert response.headers["Retry-After"] == "42"


def test_unexpected_error_is_sanitized_and_keeps_request_id() -> None:
    with TestClient(_test_app()) as client:
        response = client.get(
            "/unexpected-error",
            headers={
                "X-Request-ID": "request-500",
                "Origin": "http://frontend.test",
            },
        )

    assert response.status_code == 500
    assert response.json() == {
        "detail": "An unexpected error occurred",
        "code": "internal_error",
        "request_id": "request-500",
    }
    assert response.headers["X-Request-ID"] == "request-500"
    assert response.headers["Access-Control-Allow-Origin"] == "http://frontend.test"
    assert "Sensitive internal detail" not in response.text


def test_custom_validation_message_cannot_echo_submitted_value() -> None:
    with TestClient(_test_app()) as client:
        response = client.post(
            "/validate-custom",
            json={"value": "top-secret"},
            headers={"X-Request-ID": "request-custom-validation"},
        )

    assert response.status_code == 422
    assert response.json()["errors"][0]["message"] == "Invalid value"
    assert "top-secret" not in response.text


def test_sanitized_traceback_omits_exception_message() -> None:
    try:
        raise RuntimeError("Sensitive internal detail")
    except RuntimeError as exc:
        trace = _safe_traceback(exc)

    assert "test_sanitized_traceback_omits_exception_message" in trace
    assert "Sensitive internal detail" not in trace


def test_cors_preflight_response_keeps_request_id() -> None:
    with TestClient(_test_app()) as client:
        response = client.options(
            "/validate",
            headers={
                "Origin": "http://frontend.test",
                "Access-Control-Request-Method": "POST",
                "X-Request-ID": "request-preflight",
            },
        )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "request-preflight"
    assert response.headers["Access-Control-Allow-Origin"] == "http://frontend.test"


def test_degraded_health_response_is_standardized_and_sanitized(monkeypatch) -> None:
    db = MagicMock()
    db.execute.side_effect = RuntimeError("Sensitive database connection detail")
    monkeypatch.setattr(health_endpoint, "ping_redis", lambda: True)
    token = set_request_id("request-health")
    try:
        response = health_endpoint.health_check(db, MagicMock())
    finally:
        reset_request_id(token)

    assert response.status_code == 503
    assert json.loads(response.body) == {
        "detail": "Service dependencies are unavailable",
        "code": "service_unavailable",
        "request_id": "request-health",
    }
    assert b"Sensitive database connection detail" not in response.body
