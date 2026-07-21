import json
import logging
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.logging import (
    ConsoleLogFormatter,
    JsonLogFormatter,
    RequestContextFilter,
)
from app.core.request_context import get_request_id, reset_request_id, set_request_id
from app.middleware.request_id import RequestIdMiddleware


def _test_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)

    @app.get("/request-id")
    def request_id() -> dict[str, str]:
        return {"request_id": get_request_id()}

    return app


def test_request_id_is_propagated_to_context_and_response() -> None:
    request_id = "client-request-123"

    with TestClient(_test_app()) as client:
        response = client.get("/request-id", headers={"X-Request-ID": request_id})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id
    assert response.json() == {"request_id": request_id}


def test_invalid_request_id_is_replaced() -> None:
    with TestClient(_test_app()) as client:
        response = client.get("/request-id", headers={"X-Request-ID": "invalid id"})

    generated = response.headers["X-Request-ID"]
    assert uuid.UUID(generated)
    assert response.json() == {"request_id": generated}


def test_json_formatter_includes_request_context_and_http_fields() -> None:
    token = set_request_id("request-456")
    try:
        record = logging.LogRecord(
            name="app.request",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Request completed",
            args=(),
            exc_info=None,
        )
        record.status_code = 200
        RequestContextFilter().filter(record)
        payload = json.loads(JsonLogFormatter().format(record))
    finally:
        reset_request_id(token)

    assert payload["request_id"] == "request-456"
    assert payload["status_code"] == 200
    assert payload["message"] == "Request completed"


def test_json_formatter_includes_domain_fields_but_omits_secrets() -> None:
    record = logging.LogRecord(
        name="app.services.auth_service",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="User login completed",
        args=(),
        exc_info=None,
    )
    record.action = "login"
    record.user_id = "user-123"
    record.password = "do-not-log"
    record.access_token = "do-not-log"

    payload = json.loads(JsonLogFormatter().format(record))

    assert payload["action"] == "login"
    assert payload["user_id"] == "user-123"
    assert "password" not in payload
    assert "access_token" not in payload
    assert "do-not-log" not in json.dumps(payload)


def test_console_formatter_includes_domain_fields_but_omits_secrets() -> None:
    record = logging.LogRecord(
        name="app.services.chat_service",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Chat operation completed",
        args=(),
        exc_info=None,
    )
    record.action = "chat"
    record.conversation_id = "conversation-123"
    record.password = "do-not-log"

    output = ConsoleLogFormatter("%(message)s").format(record)

    assert "action=chat" in output
    assert "conversation_id=conversation-123" in output
    assert "password" not in output
    assert "do-not-log" not in output
