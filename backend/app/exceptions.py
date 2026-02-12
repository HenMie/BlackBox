"""Business exception hierarchy for framework-agnostic error handling.

Usage:
    from app.exceptions import NotFoundError, ConflictError
    raise NotFoundError("Character not found")

These exceptions are caught by the global handler in main.py and
converted to JSON responses with the appropriate HTTP status code.
"""


class AppError(Exception):
    """Base class for all business exceptions."""

    status_code: int = 500
    detail: str = "Internal server error"

    def __init__(self, detail: str | None = None, **context):
        self.detail = detail or self.__class__.detail
        self.context = context
        super().__init__(self.detail)


class NotFoundError(AppError):
    status_code = 404
    detail = "Resource not found"


class ConflictError(AppError):
    status_code = 409
    detail = "Resource conflict"


class ValidationError(AppError):
    status_code = 400
    detail = "Validation error"


class ForbiddenError(AppError):
    status_code = 403
    detail = "Forbidden"
