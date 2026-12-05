"""bcrypt password hashing adapter."""

import pytest

from app.adapters.security import BcryptPasswordHasher
from app.domain.exceptions import ValidationError

# Low cost: these tests run bcrypt many times and don't need real-world
# strength, only the same behavior a stronger cost factor would give.
_hasher = BcryptPasswordHasher(rounds=4)


def test_a_hash_verifies_against_its_own_password() -> None:
    hashed = _hasher.hash("correct horse battery staple")

    assert _hasher.verify("correct horse battery staple", hashed) is True


def test_a_wrong_password_does_not_verify() -> None:
    hashed = _hasher.hash("correct horse battery staple")

    assert _hasher.verify("Tr0ub4dor&3", hashed) is False


def test_the_same_password_hashes_differently_every_time() -> None:
    """Salting means two hashes of one password must not be equal."""
    assert _hasher.hash("same") != _hasher.hash("same")


def test_the_hash_fits_the_column() -> None:
    """password_hash is a String(128); bcrypt output must fit."""
    assert len(_hasher.hash("x" * 64)) <= 128


def test_a_password_over_the_bcrypt_limit_is_refused() -> None:
    with pytest.raises(ValidationError, match="72 bytes"):
        _hasher.hash("x" * 73)


def test_the_limit_counts_bytes_not_characters() -> None:
    """Multi-byte characters hit the limit sooner than their count suggests."""
    with pytest.raises(ValidationError, match="72 bytes"):
        _hasher.hash("é" * 37)  # 74 bytes


def test_a_password_at_the_limit_is_accepted() -> None:
    assert _hasher.verify("x" * 72, _hasher.hash("x" * 72)) is True


def test_verifying_an_overlong_password_is_refused_too() -> None:
    """Login verifies before it hashes; that path must refuse as well."""
    hashed = _hasher.hash("short")

    with pytest.raises(ValidationError, match="72 bytes"):
        _hasher.verify("x" * 73, hashed)
