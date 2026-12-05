"""User entity."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.domain.models.base import Entity


@dataclass
class User(Entity):
    """A person who can authenticate.

    Both ``email`` and ``username`` are unique and either one can be used to
    log in.
    """

    id: UUID
    email: str
    username: str
    password_hash: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def create(cls, email: str, username: str, password_hash: str) -> User:
        """Build an active user with fresh identity and timestamps."""
        now = datetime.now(UTC)
        return cls(
            id=uuid4(),
            email=email,
            username=username,
            password_hash=password_hash,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
