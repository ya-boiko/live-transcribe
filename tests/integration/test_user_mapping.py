"""The User entity round-trips through the database."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.adapters.orm.tables import users_table
from app.domain.models import User


@pytest.mark.asyncio
async def test_user_round_trips_through_the_database(db_session) -> None:
    user = User(
        id=uuid4(),
        email="ada@example.com",
        username="ada",
        password_hash="not-a-real-hash",
        is_active=True,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )

    db_session.add(user)
    await db_session.flush()

    loaded = (await db_session.execute(select(User))).scalar_one()

    assert loaded.email == "ada@example.com"
    assert loaded.username == "ada"
    assert loaded.is_active is True


@pytest.mark.asyncio
async def test_email_is_unique(db_session) -> None:
    from sqlalchemy.exc import IntegrityError

    for username in ("first", "second"):
        db_session.add(
            User(
                id=uuid4(),
                email="clash@example.com",
                username=username,
                password_hash="x",
                is_active=True,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )

    with pytest.raises(IntegrityError):
        await db_session.flush()


def test_users_table_has_the_expected_columns() -> None:
    assert set(users_table.columns.keys()) == {
        "id",
        "email",
        "username",
        "password_hash",
        "is_active",
        "created_at",
        "updated_at",
    }
