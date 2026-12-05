"""Settings refuse unsafe production configuration."""

import pytest

from app.settings import Settings

_DEFAULT_JWT_SECRET = "change-me-in-production-with-a-32-byte-secret"


def test_the_default_jwt_secret_is_refused_outside_debug(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The suite as a whole runs with a secret of its own (see conftest); these
    # tests are about the default, so they clear it explicitly rather than
    # depending on whatever the ambient environment holds.
    monkeypatch.delenv("JWT__SECRET_KEY", raising=False)
    monkeypatch.setenv("APP__DEBUG", "False")

    with pytest.raises(ValueError, match="JWT__SECRET_KEY"):
        Settings()


def test_the_default_jwt_secret_is_allowed_in_debug(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("JWT__SECRET_KEY", raising=False)
    monkeypatch.setenv("APP__DEBUG", "True")

    assert Settings().jwt.secret_key == _DEFAULT_JWT_SECRET


def test_a_real_secret_is_accepted_outside_debug(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP__DEBUG", "False")
    monkeypatch.setenv("JWT__SECRET_KEY", "a-genuinely-different-secret-of-enough-length")

    assert Settings().jwt.secret_key != _DEFAULT_JWT_SECRET
