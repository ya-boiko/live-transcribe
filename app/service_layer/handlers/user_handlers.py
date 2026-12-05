"""Handlers for user commands."""

import asyncio
from uuid import UUID

from app.domain.commands import CreateUserCommand
from app.domain.exceptions import ConflictError
from app.domain.models import User
from app.service_layer.core import AbstractPasswordHasher, AbstractUnitOfWork


async def handle_create_user(
    command: CreateUserCommand,
    uow: AbstractUnitOfWork,
    password_hasher: AbstractPasswordHasher,
) -> UUID:
    """Create a user, refusing identifiers that are already taken.

    Owns its transaction: opens the Unit of Work and commits explicitly. The
    command bus never commits on a handler's behalf — a write that is not
    written down does not happen.

    Uniqueness is checked before insert so the caller gets a clear conflict
    instead of a database integrity error.
    """
    async with uow:
        if uow.users is None:
            raise RuntimeError("Unit of Work is not active")

        if await uow.users.get_by_email(command.email) is not None:
            raise ConflictError(f"A user with this email already exists: {command.email}")

        if await uow.users.get_by_username(command.username) is not None:
            raise ConflictError(f"A user with this username already exists: {command.username}")

        user = User.create(
            email=command.email,
            username=command.username,
            # Hashing is a deliberately slow CPU burn; keep it off the loop.
            password_hash=await asyncio.to_thread(password_hasher.hash, command.password),
        )
        await uow.users.add(user)
        await uow.commit()
        return user.id
