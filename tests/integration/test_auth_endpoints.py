"""Authentication endpoints end to end."""

from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from dependency_injector import providers
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from app.adapters.orm.unit_of_work import SqlAlchemyUnitOfWork
from app.adapters.security import BcryptPasswordHasher
from app.domain.commands import CreateUserCommand
from app.main import create_app
from app.service_layer.core import AbstractPasswordHasher
from app.service_layer.handlers.user_handlers import handle_create_user
from app.settings import Settings


def _point_at_the_test_infrastructure(
    postgres_url: str,
    redis_host_port: tuple[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Env vars so ``create_app()`` talks to the throwaway containers.

    Shared by every fixture in this file that builds its own app: two
    fixtures repeating this by hand can drift silently if one gains a
    variable the other doesn't.
    """
    url = make_url(postgres_url)
    monkeypatch.setenv("DATABASE__HOST", url.host or "localhost")
    monkeypatch.setenv("DATABASE__PORT", str(url.port or 5432))
    monkeypatch.setenv("DATABASE__USER", url.username or "")
    monkeypatch.setenv("DATABASE__PASSWORD", url.password or "")
    monkeypatch.setenv("DATABASE__BASE", url.database or "")
    host, port = redis_host_port
    monkeypatch.setenv("VALKEY__HOST", host)
    monkeypatch.setenv("VALKEY__PORT", port)


@pytest.fixture
def client(
    postgres_url: str,
    redis_host_port: tuple[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    """An application pointed at the test database."""
    _point_at_the_test_infrastructure(postgres_url, redis_host_port, monkeypatch)
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest_asyncio.fixture
async def existing_user(session_factory) -> AsyncIterator[str]:
    """A user to authenticate as; yields their username."""
    # Low cost: bcrypt encodes its cost factor in the hash itself, so a hash
    # made at rounds=4 verifies fine against a hasher configured for more --
    # this only needs to be fast to create, not to log in with.
    await handle_create_user(
        CreateUserCommand(email="ada@example.com", username="ada", password="s3cret"),
        SqlAlchemyUnitOfWork(session_factory),
        BcryptPasswordHasher(rounds=4),
    )
    yield "ada"


def test_login_with_username_returns_a_token_pair(client: TestClient, existing_user) -> None:
    response = client.post("/api/auth/login", json={"login": "ada", "password": "s3cret"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["token_type"] == "bearer"


def test_login_with_email_works_too(client: TestClient, existing_user) -> None:
    response = client.post(
        "/api/auth/login", json={"login": "ada@example.com", "password": "s3cret"}
    )

    assert response.status_code == 200


def test_a_wrong_password_is_unauthorized(client: TestClient, existing_user) -> None:
    response = client.post("/api/auth/login", json={"login": "ada", "password": "nope"})

    assert response.status_code == 401
    assert response.json()["error_code"] == "unauthorized_error"


def test_an_unknown_login_is_unauthorized(client: TestClient) -> None:
    response = client.post("/api/auth/login", json={"login": "nobody", "password": "x"})

    assert response.status_code == 401


def test_refresh_exchanges_a_refresh_token_for_a_new_pair(
    client: TestClient, existing_user
) -> None:
    tokens = client.post("/api/auth/login", json={"login": "ada", "password": "s3cret"}).json()[
        "data"
    ]

    response = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})

    assert response.status_code == 200
    assert response.json()["data"]["access_token"]


def test_rotation_kills_the_token_it_replaced(client: TestClient, existing_user) -> None:
    """A stolen refresh token must stop working once the owner rotates it."""
    first = client.post("/api/auth/login", json={"login": "ada", "password": "s3cret"}).json()[
        "data"
    ]

    client.post("/api/auth/refresh", json={"refresh_token": first["refresh_token"]})
    reused = client.post("/api/auth/refresh", json={"refresh_token": first["refresh_token"]})

    assert reused.status_code == 401


def test_a_logged_out_refresh_token_stops_working(client: TestClient, existing_user) -> None:
    tokens = client.post("/api/auth/login", json={"login": "ada", "password": "s3cret"}).json()[
        "data"
    ]

    client.post("/api/auth/logout", json={"refresh_token": tokens["refresh_token"]})
    response = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})

    assert response.status_code == 401


def test_me_returns_the_authenticated_user(client: TestClient, existing_user) -> None:
    tokens = client.post("/api/auth/login", json={"login": "ada", "password": "s3cret"}).json()[
        "data"
    ]

    response = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["username"] == "ada"
    assert "password_hash" not in data


def test_me_without_a_token_is_unauthorized(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401


def test_me_with_a_garbage_token_is_unauthorized(client: TestClient) -> None:
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer nonsense"})

    assert response.status_code == 401


def test_an_overlong_password_is_rejected_not_crashed(client: TestClient) -> None:
    """bcrypt refuses over 72 bytes; that must not surface as a 500."""
    response = client.post("/api/auth/login", json={"login": "ada", "password": "x" * 200})

    assert response.status_code == 400
    assert response.json()["error_code"] == "validation_error"


def test_an_overlong_login_is_rejected_not_crashed(client: TestClient) -> None:
    """Before the length cap, an anonymous request planted an unbounded key,
    with a real TTL, in the same Redis that holds refresh tokens.
    """
    response = client.post("/api/auth/login", json={"login": "x" * 100_000, "password": "x"})

    assert response.status_code == 422


def test_the_suite_does_not_touch_the_developer_redis(client: TestClient) -> None:
    """Tokens must land in a throwaway container, not in someone's local Redis."""
    import os

    assert os.environ["VALKEY__PORT"] != "6379"


def test_two_refreshes_with_one_token_cannot_both_succeed(
    client: TestClient, existing_user
) -> None:
    """A refresh token is spent exactly once, even on a second, later attempt.

    These two requests run sequentially, not concurrently, so this does not
    exercise the read-then-delete race directly -- that race is closed by
    ``GETDEL`` being a single atomic Redis operation, which is verified by
    reading the code rather than by a test here. What this guards is that
    the token cannot be reused at all once it has already been spent.
    """
    tokens = client.post("/api/auth/login", json={"login": "ada", "password": "s3cret"}).json()[
        "data"
    ]

    first = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    second = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})

    assert [first.status_code, second.status_code] == [200, 401]


def test_exceeding_the_login_cap_gets_throttled(client: TestClient) -> None:
    """The whole chain works end to end, not just the exception-to-status mapping.

    Uses a login distinct from ``ada`` and from any other test's login, so
    this test's attempt count cannot be pushed over the cap by, or push a
    sibling test over the cap because of, a shared counter.
    """
    login = "throttle-probe"
    max_attempts = Settings().jwt.login_max_attempts

    for _ in range(max_attempts):
        response = client.post("/api/auth/login", json={"login": login, "password": "wrong"})
        assert response.status_code == 401

    response = client.post("/api/auth/login", json={"login": login, "password": "wrong"})

    assert response.status_code == 429
    assert response.json()["error_code"] == "too_many_requests_error"


def test_a_successful_login_resets_the_throttle(client: TestClient, existing_user) -> None:
    """Successful logins must not accumulate towards the cap.

    The counter is incremented before authentication is checked, so
    without a reset on success, a run of merely successful logins -- a
    client re-establishing its session more often than the window allows
    -- would eventually lock the account out even though every attempt
    succeeded.
    """
    max_attempts = Settings().jwt.login_max_attempts

    for _ in range(max_attempts + 3):
        response = client.post("/api/auth/login", json={"login": "ada", "password": "s3cret"})
        assert response.status_code == 200


def test_a_refresh_token_is_not_accepted_as_an_access_token(
    client: TestClient, existing_user
) -> None:
    tokens = client.post("/api/auth/login", json={"login": "ada", "password": "s3cret"}).json()[
        "data"
    ]

    response = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )

    assert response.status_code == 401


class _CountingPasswordHasher(AbstractPasswordHasher):
    """Wraps a real hasher, counting ``verify()`` calls.

    Standing in for the container's own hasher lets the test check the
    constant-time property of login by a fact -- was ``verify`` called at
    all -- rather than by measuring elapsed time, which would make the test
    flaky under the CI's own jitter.
    """

    def __init__(self, wrapped: AbstractPasswordHasher) -> None:
        self._wrapped = wrapped
        self.verify_calls = 0

    def hash(self, plain: str) -> str:
        return self._wrapped.hash(plain)

    def verify(self, plain: str, hashed: str) -> bool:
        self.verify_calls += 1
        return self._wrapped.verify(plain, hashed)


@pytest.fixture
def client_with_counting_hasher(
    postgres_url: str,
    redis_host_port: tuple[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[TestClient, _CountingPasswordHasher]]:
    """A client whose password hasher provider is swapped for a counting one.

    Overriding the provider, not monkeypatching a module function, is the
    whole point of routing hashing through a port: the hasher is a
    replaceable dependency of the container, not a name imported by the
    endpoint.
    """
    _point_at_the_test_infrastructure(postgres_url, redis_host_port, monkeypatch)

    app = create_app()
    # Low cost: this wrapped hasher only needs to behave like bcrypt, not
    # spend real bcrypt time -- the test asserts a call happened, not how
    # long it took.
    counting_hasher = _CountingPasswordHasher(BcryptPasswordHasher(rounds=4))
    app.state.container.password_hasher.override(providers.Object(counting_hasher))

    with TestClient(app) as test_client:
        yield test_client, counting_hasher


def test_login_verifies_a_password_even_for_an_unknown_login(
    client_with_counting_hasher: tuple[TestClient, _CountingPasswordHasher],
) -> None:
    """A missing user must still cost one verification.

    Short-circuiting for an unknown login would answer instantly for missing
    users and slowly for real ones, and that timing gap enumerates accounts
    just as well as a different error message would.
    """
    client, hasher = client_with_counting_hasher

    response = client.post(
        "/api/auth/login", json={"login": "nobody-at-all", "password": "irrelevant"}
    )

    assert response.status_code == 401
    assert hasher.verify_calls == 1
