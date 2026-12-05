"""Command bus behaviour."""

import logging
from dataclasses import dataclass

import pytest

from app.domain.commands import Command
from app.domain.exceptions import ValidationError
from app.service_layer.command_bus import CommandBus


@dataclass
class DoubleCommand(Command):
    value: int


@dataclass
class UnregisteredCommand(Command):
    pass


@pytest.fixture
def bus() -> CommandBus:
    return CommandBus(logger=logging.getLogger("test.command_bus"))


@pytest.mark.asyncio
async def test_execute_dispatches_to_async_handler(bus: CommandBus):
    async def handler(command: DoubleCommand) -> int:
        return command.value * 2

    bus.register(DoubleCommand, handler)

    assert await bus.execute(DoubleCommand(value=21)) == 42


@pytest.mark.asyncio
async def test_execute_dispatches_to_sync_handler(bus: CommandBus):
    def handler(command: DoubleCommand) -> int:
        return command.value * 2

    bus.register(DoubleCommand, handler)

    assert await bus.execute(DoubleCommand(value=5)) == 10


@pytest.mark.asyncio
async def test_execute_without_handler_raises(bus: CommandBus):
    with pytest.raises(ValidationError):
        await bus.execute(UnregisteredCommand())


@pytest.mark.asyncio
async def test_handler_exception_propagates(bus: CommandBus):
    async def handler(command: DoubleCommand) -> int:
        raise RuntimeError("handler blew up")

    bus.register(DoubleCommand, handler)

    with pytest.raises(RuntimeError, match="handler blew up"):
        await bus.execute(DoubleCommand(value=1))


def test_duplicate_registration_raises(bus: CommandBus):
    async def handler(command: DoubleCommand) -> None:
        return None

    bus.register(DoubleCommand, handler)

    with pytest.raises(ValueError, match="already registered"):
        bus.register(DoubleCommand, handler)


def test_registry_introspection(bus: CommandBus):
    async def handler(command: DoubleCommand) -> None:
        return None

    bus.register(DoubleCommand, handler)

    assert bus.is_registered(DoubleCommand)
    assert not bus.is_registered(UnregisteredCommand)
    assert bus.get_registered_commands() == [DoubleCommand]


@pytest.mark.asyncio
async def test_post_execute_hooks_receive_command_and_context():
    seen: list[tuple[Command, object]] = []
    bus = CommandBus(
        logger=logging.getLogger("test.command_bus"),
        post_execute_hooks=[lambda command, context: seen.append((command, context))],
    )

    async def handler(command: DoubleCommand) -> int:
        return command.value

    bus.register(DoubleCommand, handler)
    command = DoubleCommand(value=7)
    await bus.execute(command, context="caller")

    assert seen == [(command, "caller")]


@pytest.mark.asyncio
async def test_hooks_do_not_run_when_the_handler_fails():
    seen: list[Command] = []
    bus = CommandBus(
        logger=logging.getLogger("test.command_bus"),
        post_execute_hooks=[lambda command, context: seen.append(command)],
    )

    async def handler(command: DoubleCommand) -> int:
        raise RuntimeError("handler blew up")

    bus.register(DoubleCommand, handler)

    with pytest.raises(RuntimeError):
        await bus.execute(DoubleCommand(value=1))

    assert seen == []


@pytest.mark.asyncio
async def test_a_failing_hook_does_not_break_the_command():
    def exploding_hook(command: Command, context: object) -> None:
        raise RuntimeError("hook blew up")

    bus = CommandBus(
        logger=logging.getLogger("test.command_bus"),
        post_execute_hooks=[exploding_hook],
    )

    async def handler(command: DoubleCommand) -> int:
        return command.value * 2

    bus.register(DoubleCommand, handler)

    assert await bus.execute(DoubleCommand(value=4)) == 8
