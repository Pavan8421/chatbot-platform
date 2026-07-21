from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.exceptions import AppError, ProviderError, RateLimitError
from app.core.request_context import get_request_id
from app.schemas.error import ErrorResponse, FieldError


HTTP_ERROR_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    422: "validation_error",
    429: "rate_limited",
    503: "service_unavailable",
}

VALIDATION_MESSAGES = {
    "missing": "Field is required",
    "json_invalid": "Request body contains invalid JSON",
    "string_too_short": "Value is too short",
    "string_too_long": "Value is too long",
    "string_type": "Value must be a string",
    "int_type": "Value must be an integer",
    "int_parsing": "Value must be an integer",
    "float_type": "Value must be a number",
    "float_parsing": "Value must be a number",
    "bool_type": "Value must be a boolean",
    "bool_parsing": "Value must be a boolean",
    "uuid_type": "Value must be a valid UUID",
    "uuid_parsing": "Value must be a valid UUID",
    "greater_than": "Value is below the allowed range",
    "greater_than_equal": "Value is below the allowed range",
    "less_than": "Value is above the allowed range",
    "less_than_equal": "Value is above the allowed range",
}


def error_response(
    *,
    status_code: int,
    detail: str,
    code: str,
    request_id: str | None = None,
    errors: list[FieldError] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    payload = ErrorResponse(
        detail=detail,
        code=code,
        request_id=request_id or get_request_id(),
        errors=errors,
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.to_content(),
        headers=headers,
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        detail = (
            "AI provider is temporarily unavailable"
            if isinstance(exc, ProviderError)
            else exc.message
        )
        headers = None
        if exc.status_code == 401:
            headers = {"WWW-Authenticate": "Bearer"}
        elif isinstance(exc, RateLimitError):
            headers = {"Retry-After": str(exc.retry_after)}
        return error_response(
            status_code=exc.status_code,
            detail=detail,
            code=exc.code,
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return error_response(
            status_code=422,
            detail="Request validation failed",
            code="validation_error",
            errors=_validation_errors(exc),
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(_: Request, exc: HTTPException) -> JSONResponse:
        detail = (
            exc.detail
            if isinstance(exc.detail, str)
            else _status_phrase(exc.status_code)
        )
        return error_response(
            status_code=exc.status_code,
            detail=detail,
            code=HTTP_ERROR_CODES.get(exc.status_code, "http_error"),
            headers=exc.headers,
        )


def _validation_errors(exc: RequestValidationError) -> list[FieldError]:
    errors: list[FieldError] = []
    for item in exc.errors():
        location = item.get("loc", ())
        error_type = str(item.get("type") or "validation_error")
        field_parts = [
            str(part)
            for part in location
            if part not in {"body", "query", "path", "header", "cookie"}
        ]
        errors.append(
            FieldError(
                field=".".join(field_parts) or "request",
                message=VALIDATION_MESSAGES.get(error_type, "Invalid value"),
                type=error_type,
            )
        )
    return errors


def _status_phrase(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "HTTP error"
