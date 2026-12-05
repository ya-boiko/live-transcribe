"""Password hashing port."""

from abc import ABC, abstractmethod


class AbstractPasswordHasher(ABC):
    """Hashes and verifies passwords.

    A port so the algorithm is a provider swap rather than an edit of every
    handler that touches a password.
    """

    @abstractmethod
    def hash(self, plain: str) -> str:
        """Hash a plain-text password."""

    @abstractmethod
    def verify(self, plain: str, hashed: str) -> bool:
        """Verify a plain-text password against a hash."""
