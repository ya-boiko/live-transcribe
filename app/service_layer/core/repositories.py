"""Data access ports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.domain.models import User


class Repository[T](ABC):
    """Base repository interface."""

    @abstractmethod
    async def add(self, entity: T) -> None:
        """Add an entity."""

    @abstractmethod
    async def get(self, entity_id: Any) -> T | None:
        """Get an entity by id."""

    @abstractmethod
    async def delete(self, entity: T) -> None:
        """Delete an entity."""

    @abstractmethod
    async def update(self, entity: T) -> None:
        """Update an entity."""


class AbstractUserRepository(Repository[User], ABC):
    """Port for user persistence."""

    @abstractmethod
    async def get_by_email(self, email: str) -> User | None:
        """Find a user by email."""

    @abstractmethod
    async def get_by_username(self, username: str) -> User | None:
        """Find a user by username."""

    @abstractmethod
    async def get_by_login(self, login: str) -> User | None:
        """Find a user by email or username — either identifier logs in."""
