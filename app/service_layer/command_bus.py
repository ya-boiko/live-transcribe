"""Universal Command Bus for executing commands via handlers."""

from __future__ import annotations

import inspect
import logging
from collections.abc import Callable
from typing import Any

from app.domain.commands import Command
from app.domain.exceptions import ValidationError

PostExecuteHook = Callable[[Command, Any], None]


class CommandBus:
    """Command Bus for dispatching commands to their handlers.

    This implements the Command Bus pattern, which allows commands to be
    executed without knowing which handler will process them. A handler is a
    callable taking the command as its only argument; it may be sync or async.

    Example:
        bus = CommandBus(logger=logger)
        bus.register(RenameItemCommand, handle_rename_item)

        result = await bus.execute(RenameItemCommand(item_id="123", name="new"))
    """

    def __init__(
        self,
        logger: logging.Logger,
        post_execute_hooks: list[PostExecuteHook] | None = None,
    ) -> None:
        """Initialize the command bus.

        Args:
            logger: Logger instance for bus operations
            post_execute_hooks: Callables invoked after a command succeeds.
                Modules use this to observe commands without the bus knowing
                about them. A failing hook is logged and swallowed — observers
                must not break the command they observe.
        """
        self.logger = logger
        self._handlers: dict[type[Command], Callable[..., Any]] = {}
        self._post_execute_hooks = list(post_execute_hooks or [])

    def register(self, command_type: type[Command], handler: Callable[..., Any]) -> None:
        """Register a command handler.

        Args:
            command_type: Command class to handle
            handler: Handler function that processes the command

        Raises:
            ValueError: If handler is already registered for this command type
        """
        if command_type in self._handlers:
            raise ValueError(
                f"Handler already registered for command type: {command_type.__name__}"
            )

        self._handlers[command_type] = handler
        self.logger.debug(
            f"Registered handler for command: {command_type.__name__}",
            extra={"command_type": command_type.__name__, "handler": handler.__name__},
        )

    async def execute(self, command: Command, *, context: Any = None) -> Any:
        """Execute a command by dispatching to its registered handler.

        Args:
            command: Command instance to execute
            context: Optional context passed to post-execute hooks

        Returns:
            Result from the handler execution

        Raises:
            ValidationError: If no handler registered for command type
            Exception: Any exception raised by the handler
        """
        command_type = type(command)
        handler = self._handlers.get(command_type)

        if not handler:
            error_msg = f"No handler registered for command: {command_type.__name__}"
            self.logger.error(
                error_msg,
                extra={
                    "command_type": command_type.__name__,
                    "registered_commands": [cmd.__name__ for cmd in self._handlers],
                },
            )
            raise ValidationError(error_msg)

        self.logger.info(
            f"Executing command: {command_type.__name__}",
            extra={"command_type": command_type.__name__, "handler": handler.__name__},
        )

        try:
            result = handler(command)
            if inspect.isawaitable(result):
                result = await result

            self.logger.info(
                f"Command executed successfully: {command_type.__name__}",
                extra={
                    "command_type": command_type.__name__,
                    "handler": handler.__name__,
                },
            )

            self._run_post_execute_hooks(command, context)

            return result

        except Exception as e:
            self.logger.error(
                f"Command execution failed: {command_type.__name__}",
                extra={
                    "command_type": command_type.__name__,
                    "handler": handler.__name__,
                    "error": str(e),
                    "error_type": type(e).__name__,
                },
                exc_info=True,
            )
            raise

    def _run_post_execute_hooks(self, command: Command, context: Any) -> None:
        """Notify observers; a failing observer never fails the command."""
        for hook in self._post_execute_hooks:
            try:
                hook(command, context)
            except Exception:
                self.logger.exception("Post-execute hook failed for %s", type(command).__name__)

    def is_registered(self, command_type: type[Command]) -> bool:
        """Check if a handler is registered for a command type.

        Args:
            command_type: Command class to check

        Returns:
            True if handler is registered, False otherwise
        """
        return command_type in self._handlers

    def get_registered_commands(self) -> list[type[Command]]:
        """Get list of all registered command types.

        Returns:
            List of command types that have handlers registered
        """
        return list(self._handlers.keys())
