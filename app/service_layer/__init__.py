"""Service layer — application services and business operations."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from app.service_layer.core import AbstractPasswordHasher

from .command_bus import CommandBus, PostExecuteHook

__all__ = [
    "get_command_handlers",
    "setup_command_bus",
]

type UnitOfWorkFactory = Callable[[], Any]


def _with_dependencies(
    handler: Callable[..., Any],
    uow_factory: UnitOfWorkFactory,
    password_hasher: AbstractPasswordHasher,
) -> Callable[..., Any]:
    """Adapt a handler to the bus's one-argument call.

    Each command gets its own Unit of Work; the hasher is a singleton. The
    handler still opens and commits the transaction explicitly — this only
    supplies what it needs.
    """

    async def call(command: Any) -> Any:
        return await handler(command, uow_factory(), password_hasher)

    return call


def get_command_handlers(
    uow_factory: UnitOfWorkFactory, password_hasher: AbstractPasswordHasher
) -> dict:
    """Command-to-handler mapping (lazy, to avoid circular imports)."""
    from app.domain.commands import CreateUserCommand
    from app.service_layer.handlers.user_handlers import handle_create_user

    return {
        CreateUserCommand: _with_dependencies(handle_create_user, uow_factory, password_hasher),
    }


def setup_command_bus(
    uow_factory: UnitOfWorkFactory,
    password_hasher: AbstractPasswordHasher,
    logger: logging.Logger | None = None,
    post_execute_hooks: list[PostExecuteHook] | None = None,
) -> CommandBus:
    """Build the command bus with every registered handler."""
    if logger is None:
        logger = logging.getLogger(__name__)

    bus = CommandBus(logger=logger, post_execute_hooks=post_execute_hooks)

    for command_type, handler in get_command_handlers(uow_factory, password_hasher).items():
        bus.register(command_type, handler)

    logger.info(
        "Command bus initialized",
        extra={"registered_commands": [cmd.__name__ for cmd in bus.get_registered_commands()]},
    )

    return bus
