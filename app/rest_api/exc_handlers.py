"""Mapping of domain exceptions to HTTP responses."""

import re

from fastapi import Request
from fastapi.responses import JSONResponse

from app.domain.exceptions import (
    ConflictError,
    DomainException,
    ForbiddenError,
    NotFoundError,
    TooManyRequestsError,
    UnauthorizedError,
    ValidationError,
)

_STATUS_BY_EXCEPTION: dict[type[Exception], int] = {
    ValidationError: 400,
    UnauthorizedError: 401,
    ForbiddenError: 403,
    NotFoundError: 404,
    ConflictError: 409,
    TooManyRequestsError: 429,
    DomainException: 400,
}


def _error_code(exc: Exception) -> str:
    """Turn a CamelCase class name into a snake_case error code."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", type(exc).__name__).lower()


def _status_for(exc: Exception) -> int:
    """Find the status of the nearest mapped ancestor, so subclasses inherit it."""
    for klass in type(exc).__mro__:
        if klass in _STATUS_BY_EXCEPTION:
            return _STATUS_BY_EXCEPTION[klass]
    return 400


def _handle(_request: Request, exc: Exception) -> JSONResponse:
    """Single response shape for every domain exception."""
    return JSONResponse(
        status_code=_status_for(exc),
        content={"detail": str(exc), "error_code": _error_code(exc)},
    )


def get_exception_handlers() -> dict:
    """Get the mapping of exception types to handlers."""
    return dict.fromkeys(_STATUS_BY_EXCEPTION, _handle)
