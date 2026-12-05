"""Read-side queries for users."""

from uuid import UUID

from sqlalchemy import func, select

from app.adapters.orm.tables import users_table
from app.adapters.views.base_database_view import BaseDatabaseView
from app.adapters.views.dto import UserDTO

_COLUMNS = (
    users_table.c.id,
    users_table.c.email,
    users_table.c.username,
    users_table.c.is_active,
    users_table.c.created_at,
)


class UserView(BaseDatabaseView):
    """Reads users without going through repositories."""

    async def get_by_id(self, user_id: UUID) -> UserDTO | None:
        """Get a single user, or None when there is no such id."""
        result = await self.session.execute(select(*_COLUMNS).where(users_table.c.id == user_id))
        row = result.mappings().one_or_none()
        return UserDTO(**row) if row else None

    async def list_page(self, limit: int, offset: int) -> list[UserDTO]:
        """Get a page of users, newest first.

        Named ``list_page`` rather than ``list``: a method called ``list``
        shadows the builtin when its own ``list[UserDTO]`` annotation is
        evaluated, and PEP 649 defers that evaluation until something asks —
        so the failure surfaces late, looks intermittent, and takes down
        ``container.wire()`` with it.
        """
        result = await self.session.execute(
            select(*_COLUMNS).order_by(users_table.c.created_at.desc()).limit(limit).offset(offset)
        )
        return [UserDTO(**row) for row in result.mappings()]

    async def count(self) -> int:
        """Total number of users."""
        result = await self.session.execute(select(func.count()).select_from(users_table))
        return result.scalar_one()
