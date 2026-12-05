"""Default SQLAlchemy repository."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.service_layer.core import Repository


class SqlAlchemyRepository[T](Repository[T]):
    """Repository implementation on top of AsyncSession.

    Subclasses bind the type parameter and set ``model_type`` to the mapped
    class, e.g. ``class UserRepository(SqlAlchemyRepository[User])``.
    """

    model_type: type[T]

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, entity: T) -> None:
        """Add an entity to the session."""
        self.session.add(entity)

    async def get(self, entity_id: Any) -> T | None:
        """Get an entity by id."""
        return await self.session.get(self.model_type, entity_id)

    async def delete(self, entity: T) -> None:
        """Delete an entity."""
        await self.session.delete(entity)

    async def update(self, entity: T) -> None:
        """Update an entity."""
        await self.session.merge(entity)
