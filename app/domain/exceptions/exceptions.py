"""Domain exceptions."""


class DomainException(Exception):
    """Base exception for all domain-related errors."""


class InvalidAudioFrame(DomainException, ValueError):
    """A PCM frame has an invalid sample count or byte alignment."""


class ValidationError(DomainException):
    """Raised when validation of user data fails."""

    def __init__(self, message: str, field: str | None = None) -> None:
        self.message = message
        self.field = field
        super().__init__(message)

    def __str__(self) -> str:
        if self.field:
            return f"Validation error in '{self.field}': {self.message}"
        return f"Validation error: {self.message}"


class UnauthorizedError(DomainException):
    """The caller is not authenticated."""


class ForbiddenError(DomainException):
    """Authenticated, but the action is not permitted."""


class NotFoundError(DomainException):
    """The requested object does not exist."""


class ConflictError(DomainException):
    """The action conflicts with the current state."""


class TooManyRequestsError(DomainException):
    """The caller exceeded a rate limit."""
