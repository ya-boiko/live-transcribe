"""Base view for read-only queries."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession


class BaseDatabaseView:
    """Database implementation of view."""

    def __init__(self, session: AsyncSession):
        """Initialize view with database session.

        Args:
            session: SQLAlchemy async session
        """
        self.session = session
