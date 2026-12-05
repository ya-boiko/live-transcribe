"""UserView read-side queries."""

import pytest

from app.adapters.repo import UserRepository
from app.adapters.views.user_view import UserView
from app.domain.models import User


async def _add(session, email: str, username: str) -> User:
    user = User.create(email=email, username=username, password_hash="x")
    await UserRepository(session).add(user)
    await session.flush()
    return user


@pytest.mark.asyncio
async def test_get_by_id_returns_a_dto_without_the_password_hash(db_session) -> None:
    user = await _add(db_session, "ada@example.com", "ada")

    dto = await UserView(db_session).get_by_id(user.id)

    assert dto is not None
    assert dto.email == "ada@example.com"
    assert not hasattr(dto, "password_hash")


@pytest.mark.asyncio
async def test_missing_user_is_none(db_session) -> None:
    from uuid import uuid4

    assert await UserView(db_session).get_by_id(uuid4()) is None


@pytest.mark.asyncio
async def test_list_is_paginated_and_count_is_total(db_session) -> None:
    for index in range(3):
        await _add(db_session, f"user{index}@example.com", f"user{index}")
    view = UserView(db_session)

    page = await view.list_page(limit=2, offset=0)

    assert len(page) == 2
    assert await view.count() == 3
