"""REST API utility functions."""

from uuid import UUID

from app.domain.exceptions import ValidationError


def parse_uuid_from_any(value: str | UUID) -> UUID:
    """Parse a UUID from a string or pass through if already a UUID.

    Raises ValidationError if the string is not a valid UUID; the shared
    exception handler turns it into a 400 with the standard error shape.
    """
    if isinstance(value, UUID):
        return value
    try:
        return UUID(value)
    except (ValueError, AttributeError) as err:
        raise ValidationError(f"Invalid UUID: {value}") from err
