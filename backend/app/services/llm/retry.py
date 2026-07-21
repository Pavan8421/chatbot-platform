from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import math

import httpx


RETRYABLE_STATUS_CODES = frozenset({408, 409, 429})


def is_retryable_response(response: httpx.Response) -> bool:
    if response.status_code < 400:
        return False
    directive = response.headers.get("x-should-retry", "").strip().lower()
    if directive == "true":
        return True
    if directive == "false":
        return False
    return (
        response.status_code in RETRYABLE_STATUS_CODES
        or response.status_code >= 500
    )


def calculate_retry_delay(
    *,
    retry_index: int,
    base_delay_seconds: float,
    max_delay_seconds: float,
    random_value: float,
    response: httpx.Response | None = None,
) -> float:
    retry_after = _retry_after_seconds(response) if response is not None else None
    if retry_after is not None:
        return retry_after

    cap = min(max_delay_seconds, base_delay_seconds * (2**retry_index))
    jitter_ratio = min(1.0, max(0.0, random_value))
    return (cap / 2) + ((cap / 2) * jitter_ratio)


def _retry_after_seconds(
    response: httpx.Response,
    *,
    now: datetime | None = None,
) -> float | None:
    value = response.headers.get("Retry-After")
    if not value:
        return None

    try:
        seconds = float(value)
        return max(0.0, seconds) if math.isfinite(seconds) else None
    except ValueError:
        pass

    try:
        retry_at = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    return max(0.0, (retry_at - current).total_seconds())
