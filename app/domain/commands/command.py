"""Base command class for command pattern."""

from dataclasses import asdict, dataclass


@dataclass
class Command:
    """Base class for all commands in the application."""

    def to_dict(self) -> dict:
        """Convert command to dictionary.

        Returns:
            Dictionary representation of the command
        """
        return asdict(self)
