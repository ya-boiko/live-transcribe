"""Unit of Work port for transaction management."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.service_layer.core.repositories import AbstractUserRepository


class AbstractUnitOfWork(ABC):
    """Unit of Work port.

    Services depend on this, not on a concrete implementation.
    """

    users: AbstractUserRepository | None

    @abstractmethod
    async def __aenter__(self) -> AbstractUnitOfWork:
        """Enter the async context."""

    @abstractmethod
    async def __aexit__(self, *args: Any) -> None:
        """Exit the context, rolling back anything uncommitted."""

    @abstractmethod
    async def commit(self) -> None:
        """Commit changes."""

    @abstractmethod
    async def rollback(self) -> None:
        """Roll back changes."""
