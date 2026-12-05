"""HTTP middleware for request-scoped database sessions."""

from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.types import ASGIApp, Receive, Scope, Send

from app.adapters.orm.session_context import reset_request_db_session, set_request_db_session


class DbSessionMiddleware:
    """ASGI middleware that manages a single database session per HTTP request.

    Creates an AsyncSession at the start of each request, publishes it through
    the adapters-layer session context, and closes it after the response.
    Views and services share this session within a request, which keeps the
    connection pool from being exhausted.
    """

    def __init__(self, app: ASGIApp, session_factory: Callable[[], AsyncSession]) -> None:
        self.app = app
        self.session_factory = session_factory

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        session = self.session_factory()
        token = set_request_db_session(session)
        try:
            await self.app(scope, receive, send)
        finally:
            reset_request_db_session(token)
            await session.close()
