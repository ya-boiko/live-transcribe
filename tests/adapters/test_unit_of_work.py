"""Session lifecycle contract of the SQLAlchemy Unit of Work.

No database is involved: the UoW only decides which session to use, when to
close it and when to roll back, so a recording fake is enough. The
request-scoped branch is the risky one — the web layer publishes its session
through the adapters-layer context, and the UoW must reuse it without closing
it, or entities stop being readable while the response is serialized.
"""

from collections.abc import Iterator
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.orm.session_context import (
    get_request_db_session,
    reset_request_db_session,
    set_request_db_session,
)
from app.adapters.orm.unit_of_work import SqlAlchemyUnitOfWork


class FakeSession:
    """Records the calls the Unit of Work makes on a session."""

    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False
        self.closed = False

    async def commit(self) -> None:
        """Record a commit."""
        self.committed = True

    async def rollback(self) -> None:
        """Record a rollback."""
        self.rolled_back = True

    async def close(self) -> None:
        """Record a close."""
        self.closed = True


def _uow_over(session: FakeSession) -> SqlAlchemyUnitOfWork:
    """Build a Unit of Work whose factory hands out this session."""
    return SqlAlchemyUnitOfWork(session_factory=lambda: cast(AsyncSession, session))


@pytest.fixture(autouse=True)
def _context_is_clean() -> Iterator[None]:
    """Fail loudly if a previous test leaked a session into the contextvar."""
    assert get_request_db_session() is None
    yield


@pytest.fixture
def request_session() -> Iterator[FakeSession]:
    """Publish a session in the request context, the way the middleware does."""
    session = FakeSession()
    token = set_request_db_session(cast(AsyncSession, session))
    try:
        yield session
    finally:
        reset_request_db_session(token)


@pytest.mark.asyncio
async def test_outside_a_request_the_uow_creates_and_closes_its_own_session():
    session = FakeSession()

    async with _uow_over(session) as uow:
        assert uow.session is session

    assert session.closed


@pytest.mark.asyncio
async def test_inside_a_request_the_uow_reuses_the_published_session(request_session):
    def factory():
        raise AssertionError("the UoW must not create a session inside a request")

    uow = SqlAlchemyUnitOfWork(session_factory=factory)

    async with uow:
        assert uow.session is request_session

    assert not request_session.closed


@pytest.mark.asyncio
async def test_commit_commits_the_session_and_marks_the_transaction_done():
    session = FakeSession()
    uow = _uow_over(session)

    async with uow:
        await uow.commit()
        # _committed is internal state, but it is the only place the "already
        # committed" decision is recorded, so pin it here.
        assert uow._committed

    assert session.committed


@pytest.mark.asyncio
async def test_an_exception_without_a_commit_rolls_back():
    session = FakeSession()

    with pytest.raises(RuntimeError, match="boom"):
        async with _uow_over(session):
            raise RuntimeError("boom")

    assert session.rolled_back
    assert not session.committed


@pytest.mark.asyncio
async def test_a_successful_commit_is_not_followed_by_a_rollback():
    session = FakeSession()
    uow = _uow_over(session)

    async with uow:
        await uow.commit()

    assert session.committed
    assert not session.rolled_back
