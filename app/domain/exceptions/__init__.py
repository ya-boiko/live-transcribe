"""Domain exceptions."""

from .exceptions import (
    ConflictError,
    DomainException,
    ForbiddenError,
    InvalidAudioFrame,
    NotFoundError,
    TooManyRequestsError,
    UnauthorizedError,
    ValidationError,
)

__all__ = [
    "ConflictError",
    "DomainException",
    "ForbiddenError",
    "InvalidAudioFrame",
    "NotFoundError",
    "TooManyRequestsError",
    "UnauthorizedError",
    "ValidationError",
]
