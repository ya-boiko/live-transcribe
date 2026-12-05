"""Access and refresh token handling."""

import jwt
import pytest

from app.service_layer.services.jwt_token_service import JWTTokenService


class FakeRedis:
    """Minimal stand-in for the Redis client the service uses."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.expirations: dict[str, int] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.values[key] = value
        if ex is not None:
            self.expirations[key] = ex

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def delete(self, key: str) -> None:
        self.values.pop(key, None)

    async def getdel(self, key: str) -> str | None:
        return self.values.pop(key, None)


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def service(redis: FakeRedis) -> JWTTokenService:
    return JWTTokenService(
        secret_key="test-secret-key-at-least-32-bytes-long",
        algorithm="HS256",
        access_token_expire_minutes=15,
        refresh_token_expire_days=30,
        redis_prefix="refresh_token:",
        redis_client=redis,
    )


def test_an_access_token_carries_the_user_and_its_type(service: JWTTokenService) -> None:
    token = service.create_access_token(user_id="abc", username="ada")

    payload = service.decode_access_token(token)

    assert payload["sub"] == "abc"
    assert payload["username"] == "ada"
    assert payload["type"] == "access"


def test_a_token_signed_with_another_secret_is_rejected(service: JWTTokenService) -> None:
    forged = jwt.encode({"sub": "abc"}, "another-secret-key-at-least-32-bytes", algorithm="HS256")

    with pytest.raises(jwt.InvalidTokenError):
        service.decode_access_token(forged)


def test_refresh_tokens_are_opaque_and_unique(service: JWTTokenService) -> None:
    first = service.create_refresh_token()
    second = service.create_refresh_token()

    assert first != second
    assert "." not in first


@pytest.mark.asyncio
async def test_a_stored_refresh_token_carries_its_expiry(
    service: JWTTokenService, redis: FakeRedis
) -> None:
    token = service.create_refresh_token()
    await service.store_refresh_token(token, "user-1")

    assert redis.expirations[f"refresh_token:{token}"] == 30 * 86400


@pytest.mark.asyncio
async def test_a_revoked_refresh_token_resolves_to_nothing(service: JWTTokenService) -> None:
    token = service.create_refresh_token()
    await service.store_refresh_token(token, "user-1")

    await service.revoke_refresh_token(token)

    assert await service.consume_refresh_token(token) is None


@pytest.mark.asyncio
async def test_consuming_a_refresh_token_returns_its_user_once(
    service: JWTTokenService,
) -> None:
    token = service.create_refresh_token()
    await service.store_refresh_token(token, "user-1")

    assert await service.consume_refresh_token(token) == "user-1"
    assert await service.consume_refresh_token(token) is None


@pytest.mark.asyncio
async def test_consuming_an_unknown_token_returns_nothing(service: JWTTokenService) -> None:
    assert await service.consume_refresh_token("never-issued") is None
