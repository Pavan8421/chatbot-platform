import logging
import traceback
from pathlib import Path

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.error_handlers import error_response


logger = logging.getLogger("app.error_boundary")


class ErrorBoundaryMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def track_response(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, track_response)
        except Exception as exc:
            logger.error(
                "Unhandled request exception",
                extra={
                    "action": "internal_error",
                    "method": scope["method"],
                    "path": scope["path"],
                    "status_code": 500,
                    "error_type": type(exc).__name__,
                    "error_trace": _safe_traceback(exc),
                },
            )
            if response_started:
                raise
            response = error_response(
                status_code=500,
                detail="An unexpected error occurred",
                code="internal_error",
            )
            await response(scope, receive, send)


def _safe_traceback(exc: Exception) -> str:
    frames = traceback.extract_tb(exc.__traceback__)
    return " <- ".join(
        f"{Path(frame.filename).name}:{frame.lineno}:{frame.name}"
        for frame in frames
    )
