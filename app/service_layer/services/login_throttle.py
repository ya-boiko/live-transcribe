"""Rate limiting for login attempts."""

from typing import Any

from app.domain.exceptions import TooManyRequestsError


class LoginThrottle:
    """Caps login attempts per identifier within a fixed window.

    The window's length is set once, on the first attempt, and is not
    extended by the attempts that follow -- it expires a fixed time after
    that first attempt, not after the most recent one.

    This closes password guessing against one known, fixed login: every
    attempt costs a bcrypt verification, roughly a quarter second of CPU,
    and without a cap that is a working oracle. It does **not** cap CPU
    spent on anonymous traffic in general -- the counter is keyed by the
    login itself, and the space of possible logins is unbounded, so a
    caller that sends a fresh random login on every request never reaches
    the cap and still burns its quarter second each time. A deployment that
    needs protection against that wants it enforced upstream, at the proxy
    or ingress, where trusting a client IP is a decision that deployment is
    positioned to make.
    """

    def __init__(self, redis_client: Any, max_attempts: int, window_seconds: int) -> None:
        self._redis = redis_client
        self._max_attempts = max_attempts
        self._window_seconds = window_seconds

    async def check_and_count(self, identifier: str) -> None:
        """Count this attempt, refusing the ones past the cap.

        Raises:
            TooManyRequestsError: when the identifier is over its cap.
        """
        key = f"login_attempts:{identifier}"
        attempts = await self._redis.incr(key)
        # NX, and on every attempt, not only the first: a process that dies
        # or loses its Redis connection between INCR and EXPIRE would
        # otherwise leave a counter key with no TTL, locking the identifier
        # out forever with no way to clear it short of reaching into Redis
        # by hand. NX keeps the window fixed from the first attempt even
        # though every attempt now issues the command.
        await self._redis.expire(key, self._window_seconds, nx=True)
        if attempts > self._max_attempts:
            raise TooManyRequestsError("Too many login attempts, try again later")

    async def reset(self, identifier: str) -> None:
        """Clear the counter for an identifier.

        Call after a successful login. The counter is incremented before
        authentication succeeds or fails, so without a reset a run of
        merely successful logins -- a mobile client re-establishing its
        session, a service account polling on a schedule -- would still
        exhaust the cap and lock the account out of logging in at all.
        """
        await self._redis.delete(f"login_attempts:{identifier}")
