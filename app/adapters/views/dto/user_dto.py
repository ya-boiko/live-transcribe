"""Read-side representation of a user."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class UserDTO(BaseModel):
    """A user as the API exposes it — never carries the password hash."""

    id: UUID
    email: str
    username: str
    is_active: bool
    created_at: datetime
