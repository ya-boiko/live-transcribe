"""UserRepository lookups."""

import pytest

from app.adapters.repo import UserRepository
from app.domain.models import User


async def _add(session, email: str, username: str) -> User:
    user = User.create(email=email, username=username, password_hash="x")
    repo = UserRepository(session)
    await repo.add(user)
    await session.flush()
    return user


@pytest.mark.asyncio
async def test_get_by_email_finds_the_user(db_session) -> None:
    await _add(db_session, "ada@example.com", "ada")

    found = await UserRepository(db_session).get_by_email("ada@example.com")

    assert found is not None
    assert found.username == "ada"


@pytest.mark.asyncio
async def test_get_by_username_finds_the_user(db_session) -> None:
    await _add(db_session, "grace@example.com", "grace")

    found = await UserRepository(db_session).get_by_username("grace")

    assert found is not None
    assert found.email == "grace@example.com"


@pytest.mark.asyncio
async def test_get_by_login_accepts_either_identifier(db_session) -> None:
    await _add(db_session, "alan@example.com", "alan")
    repo = UserRepository(db_session)

    by_email = await repo.get_by_login("alan@example.com")
    by_username = await repo.get_by_login("alan")

    assert by_email is not None
    assert by_username is not None
    assert by_email.id == by_username.id


@pytest.mark.asyncio
async def test_missing_user_is_none(db_session) -> None:
    assert await UserRepository(db_session).get_by_login("nobody") is None
