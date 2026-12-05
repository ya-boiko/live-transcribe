"""Commands operating on users."""

from dataclasses import dataclass

from app.domain.commands.command import Command


@dataclass
class CreateUserCommand(Command):
    """Create a user with a plain-text password, hashed by the handler."""

    email: str
    username: str
    password: str
