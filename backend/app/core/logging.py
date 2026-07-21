import json
import logging
import logging.config
from datetime import datetime, timezone

from app.core.request_context import get_request_id


STRUCTURED_FIELDS = (
    "method",
    "path",
    "status_code",
    "duration_ms",
    "client_ip",
    "action",
    "stage",
    "user_id",
    "project_id",
    "conversation_id",
    "message_id",
    "file_id",
    "provider_file_id",
    "provider",
    "model",
    "token_usage",
    "file_count",
    "message_count",
    "size_bytes",
    "cache_scope",
    "cache_status",
    "rate_limit",
    "rate_count",
    "error_type",
    "error_trace",
    "retry_attempt",
    "max_attempts",
    "retry_delay_ms",
)


class RequestContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc,
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        for field in STRUCTURED_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


class ConsoleLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        context = " ".join(
            f"{field}={getattr(record, field)}"
            for field in STRUCTURED_FIELDS
            if getattr(record, field, None) is not None
        )
        return f"{message} {context}" if context else message


def configure_logging(*, level: str, log_format: str) -> None:
    normalized_level = level.upper()
    if normalized_level not in logging.getLevelNamesMapping():
        normalized_level = "INFO"

    formatter: dict[str, object]
    if log_format == "json":
        formatter = {"()": JsonLogFormatter}
    else:
        formatter = {
            "()": ConsoleLogFormatter,
            "format": (
                "%(asctime)s %(levelname)s %(name)s "
                "[request_id=%(request_id)s] %(message)s"
            ),
        }

    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "filters": {
                "request_context": {
                    "()": RequestContextFilter,
                },
            },
            "formatters": {
                "default": formatter,
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                    "filters": ["request_context"],
                    "stream": "ext://sys.stdout",
                },
            },
            "root": {
                "level": normalized_level,
                "handlers": ["console"],
            },
        }
    )
