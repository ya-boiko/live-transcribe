"""Request-scoped database session context.

Lives in the adapters layer so the ORM never imports the web layer:
DbSessionMiddleware writes the session here, the Unit of Work reads it.
"""

import contextvars

from sqlalchemy.ext.asyncio import AsyncSession

_request_db_session: contextvars.ContextVar[AsyncSession | None] = contextvars.ContextVar(
    "request_db_session", default=None
)


def get_request_db_session() -> AsyncSession | None:
    """Get the current request-scoped session (None outside an HTTP request)."""
    return _request_db_session.get()


def set_request_db_session(session: AsyncSession) -> contextvars.Token:
    """Bind a session to the current context; returns a token for reset."""
    return _request_db_session.set(session)


def reset_request_db_session(token: contextvars.Token) -> None:
    """Restore the previous context value."""
    _request_db_session.reset(token)
