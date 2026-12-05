"""Repository for User."""

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.orm.tables import users_table
from app.adapters.repo.sqlalchemy_repository import SqlAlchemyRepository
from app.domain.models import User
from app.service_layer.core.repositories import AbstractUserRepository


class UserRepository(SqlAlchemyRepository[User], AbstractUserRepository):
    """Persistence for the User entity."""

    model_type = User

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def get_by_email(self, email: str) -> User | None:
        """Find a user by email."""
        result = await self.session.execute(select(User).where(users_table.c.email == email))
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        """Find a user by username."""
        result = await self.session.execute(select(User).where(users_table.c.username == username))
        return result.scalar_one_or_none()

    async def get_by_login(self, login: str) -> User | None:
        """Find a user by email or username — either identifier logs in."""
        result = await self.session.execute(
            select(User).where(or_(users_table.c.email == login, users_table.c.username == login))
        )
        return result.scalar_one_or_none()
