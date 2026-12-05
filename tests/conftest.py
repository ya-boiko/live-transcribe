"""Shared fixtures.

Docker-dependent fixtures live in tests/integration/conftest.py so that a
fast unit-test run does not depend on Docker being available.
"""

from collections.abc import Iterator

import pytest

# Settings refuse the template's default JWT secret unless debug is on. The
# suite deliberately keeps debug off, the way a deployment runs, so it needs a
# secret of its own instead. tests/test_settings.py overrides both variables.
_TEST_JWT_SECRET = "jwt-secret-used-by-the-test-suite-only-and-long-enough"


@pytest.fixture(scope="session", autouse=True)
def _jwt_secret_for_the_suite() -> Iterator[None]:
    """Give every test a JWT secret that is not the template default."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("JWT__SECRET_KEY", _TEST_JWT_SECRET)
        yield
