class AppError(Exception):
    """Base application error mapped to an HTTP response."""

    def __init__(self, message: str, *, status_code: int = 400, code: str = "app_error"):
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", *, code: str = "not_found"):
        super().__init__(message, status_code=404, code=code)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Unauthorized", *, code: str = "unauthorized"):
        super().__init__(message, status_code=401, code=code)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Forbidden", *, code: str = "forbidden"):
        super().__init__(message, status_code=403, code=code)


class ConflictError(AppError):
    def __init__(self, message: str = "Conflict", *, code: str = "conflict"):
        super().__init__(message, status_code=409, code=code)


class RateLimitError(AppError):
    def __init__(
        self,
        message: str = "Too many requests",
        *,
        code: str = "rate_limited",
        retry_after: int = 1,
    ):
        self.retry_after = max(1, retry_after)
        super().__init__(message, status_code=429, code=code)


class ProviderError(AppError):
    def __init__(
        self,
        message: str = "Upstream provider unavailable",
        *,
        code: str = "provider_error",
    ):
        super().__init__(message, status_code=503, code=code)
