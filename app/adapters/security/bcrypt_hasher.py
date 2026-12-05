"""bcrypt implementation of the password hashing port."""

import bcrypt

from app.domain.exceptions import ValidationError
from app.service_layer.core import AbstractPasswordHasher

# bcrypt refuses anything longer; it counts bytes, not characters, so a short
# string of multi-byte characters can exceed it.
MAX_PASSWORD_BYTES = 72


class BcryptPasswordHasher(AbstractPasswordHasher):
    """Hashes passwords with bcrypt."""

    def __init__(self, rounds: int) -> None:
        self._rounds = rounds

    def hash(self, plain: str) -> str:
        """Hash a plain-text password."""
        return bcrypt.hashpw(self._encode(plain), bcrypt.gensalt(self._rounds)).decode()

    def verify(self, plain: str, hashed: str) -> bool:
        """Verify a plain-text password against a hash."""
        return bcrypt.checkpw(self._encode(plain), hashed.encode())

    @staticmethod
    def _encode(plain: str) -> bytes:
        """Encode the password, refusing what bcrypt cannot hash."""
        encoded = plain.encode()
        if len(encoded) > MAX_PASSWORD_BYTES:
            raise ValidationError(
                f"Password must not exceed {MAX_PASSWORD_BYTES} bytes", field="password"
            )
        return encoded
