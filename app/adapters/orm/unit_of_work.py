"""SQLAlchemy Unit of Work implementation."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.orm.session_context import get_request_db_session
from app.adapters.repo import UserRepository
from app.service_layer.core import AbstractUnitOfWork

logger = logging.getLogger(__name__)


class SqlAlchemyUnitOfWork(AbstractUnitOfWork):
    """Unit of Work on top of SQLAlchemy.

    Inside an HTTP request it reuses the session created by
    DbSessionMiddleware and does not close it, which keeps entities usable
    after commit for response serialization. In background processes it
    creates and owns its own session.
    """

    def __init__(self, session_factory: Callable[[], AsyncSession]) -> None:
        self.session_factory = session_factory
        self.session: AsyncSession | None = None
        self._committed = False
        self._owns_session = True
        self.users: UserRepository | None = None

    async def __aenter__(self) -> SqlAlchemyUnitOfWork:
        """Take the request session, or create our own."""
        request_session = get_request_db_session()
        if request_session:
            self.session = request_session
            self._owns_session = False
        else:
            self.session = self.session_factory()
            self._owns_session = True
        self._committed = False
        self.users = UserRepository(self.session)
        return self

    async def __aexit__(self, *args: Any) -> None:
        """Roll back on exception and release the session if we own it."""
        if not self.session:
            return

        try:
            if args[0] is not None:
                await self.rollback()
        finally:
            if self._owns_session:
                await self.session.close()
            self.session = None
            self.users = None

    async def commit(self) -> None:
        """Commit changes."""
        if self.session:
            await self.session.commit()
            self._committed = True

    async def rollback(self) -> None:
        """Roll back changes."""
        if self.session:
            await self.session.rollback()
