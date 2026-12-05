"""Creating a user through the command handler."""

import pytest

from app.adapters.orm.unit_of_work import SqlAlchemyUnitOfWork
from app.adapters.repo import UserRepository
from app.adapters.security import BcryptPasswordHasher
from app.domain.commands import CreateUserCommand
from app.domain.exceptions import ConflictError
from app.service_layer.handlers.user_handlers import handle_create_user

# Low cost: this is a test, not a login path, and does not need bcrypt's
# real-world strength -- it needs to run fast, many times, in this suite.
_password_hasher = BcryptPasswordHasher(rounds=4)


@pytest.mark.asyncio
async def test_a_created_user_is_persisted_with_a_hashed_password(session_factory) -> None:
    command = CreateUserCommand(email="ada@example.com", username="ada", password="s3cret")

    user_id = await handle_create_user(
        command, SqlAlchemyUnitOfWork(session_factory), _password_hasher
    )

    async with session_factory() as session:
        stored = await UserRepository(session).get_by_email("ada@example.com")

    assert stored is not None
    assert stored.id == user_id
    assert stored.password_hash != "s3cret"
    assert _password_hasher.verify("s3cret", stored.password_hash) is True


@pytest.mark.asyncio
async def test_a_duplicate_email_is_a_conflict(session_factory) -> None:
    await handle_create_user(
        CreateUserCommand(email="dup@example.com", username="first", password="x"),
        SqlAlchemyUnitOfWork(session_factory),
        _password_hasher,
    )

    with pytest.raises(ConflictError, match="email"):
        await handle_create_user(
            CreateUserCommand(email="dup@example.com", username="second", password="x"),
            SqlAlchemyUnitOfWork(session_factory),
            _password_hasher,
        )


@pytest.mark.asyncio
async def test_a_duplicate_username_is_a_conflict(session_factory) -> None:
    await handle_create_user(
        CreateUserCommand(email="one@example.com", username="dup", password="x"),
        SqlAlchemyUnitOfWork(session_factory),
        _password_hasher,
    )

    with pytest.raises(ConflictError, match="username"):
        await handle_create_user(
            CreateUserCommand(email="two@example.com", username="dup", password="x"),
            SqlAlchemyUnitOfWork(session_factory),
            _password_hasher,
        )


@pytest.mark.asyncio
async def test_the_command_bus_dispatches_creation(session_factory) -> None:
    """The bus supplies a Unit of Work; the handler still commits explicitly."""
    from app.service_layer import setup_command_bus

    bus = setup_command_bus(
        uow_factory=lambda: SqlAlchemyUnitOfWork(session_factory),
        password_hasher=_password_hasher,
    )

    user_id = await bus.execute(
        CreateUserCommand(email="via-bus@example.com", username="viabus", password="x")
    )

    async with session_factory() as session:
        stored = await UserRepository(session).get_by_email("via-bus@example.com")

    assert stored is not None
    assert stored.id == user_id
