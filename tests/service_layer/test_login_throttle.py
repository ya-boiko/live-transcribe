"""Login attempts are capped per identifier."""

import pytest

from app.domain.exceptions import TooManyRequestsError
from app.service_layer.services.login_throttle import LoginThrottle


class FakeRedis:
    """Counter-only stand-in for the Redis client the throttle uses.

    Honors NX the way real Redis EXPIRE NX does: once a key has a TTL, a
    later call with nx=True leaves it alone instead of overwriting it, so
    the fake can stand in for the crash-safety behavior under test.
    """

    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.expirations: dict[str, int] = {}
        self.expire_calls: list[str] = []

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, seconds: int, nx: bool = False) -> None:
        self.expire_calls.append(key)
        if nx and key in self.expirations:
            return
        self.expirations[key] = seconds

    async def delete(self, key: str) -> None:
        self.counts.pop(key, None)
        self.expirations.pop(key, None)


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def throttle(redis: FakeRedis) -> LoginThrottle:
    return LoginThrottle(redis_client=redis, max_attempts=3, window_seconds=300)


@pytest.mark.asyncio
async def test_attempts_under_the_cap_pass(throttle: LoginThrottle) -> None:
    for _ in range(3):
        await throttle.check_and_count("ada")


@pytest.mark.asyncio
async def test_the_attempt_over_the_cap_is_refused(throttle: LoginThrottle) -> None:
    for _ in range(3):
        await throttle.check_and_count("ada")

    with pytest.raises(TooManyRequestsError):
        await throttle.check_and_count("ada")


@pytest.mark.asyncio
async def test_identifiers_are_counted_separately(throttle: LoginThrottle) -> None:
    for _ in range(3):
        await throttle.check_and_count("ada")

    await throttle.check_and_count("grace")


@pytest.mark.asyncio
async def test_the_window_is_set_on_the_first_attempt(
    throttle: LoginThrottle, redis: FakeRedis
) -> None:
    await throttle.check_and_count("ada")

    assert redis.expirations["login_attempts:ada"] == 300


@pytest.mark.asyncio
async def test_expire_is_called_on_every_attempt_not_only_the_first(
    throttle: LoginThrottle, redis: FakeRedis
) -> None:
    """A crash between INCR and EXPIRE must not leave a key with no TTL.

    Issuing EXPIRE NX on every attempt, not only when the counter is 1,
    closes that window regardless of which attempt is interrupted.
    """
    await throttle.check_and_count("ada")
    await throttle.check_and_count("ada")

    assert redis.expire_calls == ["login_attempts:ada", "login_attempts:ada"]


@pytest.mark.asyncio
async def test_the_window_stays_fixed_from_the_first_attempt(
    throttle: LoginThrottle, redis: FakeRedis
) -> None:
    """NX means a later attempt cannot push the window's expiry back out."""
    await throttle.check_and_count("ada")
    redis.expirations["login_attempts:ada"] = 1  # simulate the window nearly elapsed

    await throttle.check_and_count("ada")

    assert redis.expirations["login_attempts:ada"] == 1


@pytest.mark.asyncio
async def test_reset_clears_the_counter(throttle: LoginThrottle, redis: FakeRedis) -> None:
    await throttle.check_and_count("ada")
    await throttle.check_and_count("ada")

    await throttle.reset("ada")

    assert "login_attempts:ada" not in redis.counts
    assert "login_attempts:ada" not in redis.expirations


@pytest.mark.asyncio
async def test_after_a_reset_the_identifier_gets_a_fresh_cap(throttle: LoginThrottle) -> None:
    for _ in range(3):
        await throttle.check_and_count("ada")

    await throttle.reset("ada")

    for _ in range(3):
        await throttle.check_and_count("ada")
