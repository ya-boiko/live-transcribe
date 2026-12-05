"""JWT access tokens and opaque refresh tokens."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt


class JWTTokenService:
    """Issues short-lived JWT access tokens and opaque refresh tokens.

    Refresh tokens are opaque and stored in Redis, so revoking one is a
    delete. Access tokens are stateless and simply expire.
    """

    def __init__(
        self,
        secret_key: str,
        algorithm: str,
        access_token_expire_minutes: int,
        refresh_token_expire_days: int,
        redis_prefix: str,
        redis_client: Any,
    ) -> None:
        self._secret_key = secret_key
        self._algorithm = algorithm
        self._access_token_expire_minutes = access_token_expire_minutes
        self._refresh_token_expire_days = refresh_token_expire_days
        self._redis_prefix = redis_prefix
        self._redis = redis_client

    def create_access_token(self, user_id: str, username: str) -> str:
        """Create a signed access token."""
        now = datetime.now(UTC)
        payload = {
            "sub": user_id,
            "username": username,
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=self._access_token_expire_minutes),
        }
        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def decode_access_token(self, token: str) -> dict:
        """Decode and validate an access token.

        Raises:
            jwt.InvalidTokenError: on any validation failure.
        """
        return jwt.decode(token, self._secret_key, algorithms=[self._algorithm])

    def create_refresh_token(self) -> str:
        """Create an opaque refresh token."""
        return secrets.token_urlsafe(64)

    async def store_refresh_token(self, token: str, user_id: str) -> None:
        """Store a refresh token with its expiry."""
        await self._redis.set(
            f"{self._redis_prefix}{token}",
            user_id,
            ex=self._refresh_token_expire_days * 86400,
        )

    async def consume_refresh_token(self, token: str) -> str | None:
        """Resolve a refresh token and invalidate it in one atomic step.

        Reading and deleting separately would let two concurrent refreshes
        with the same token both succeed, which turns rotation from a theft
        signal into decoration. ``GETDEL`` closes that window; it only needs
        Redis 6.2+ itself, but the base's actual floor is Redis 7.0+ (see
        README) because login throttling elsewhere relies on ``EXPIRE ...
        NX``.
        """
        return await self._redis.getdel(f"{self._redis_prefix}{token}")

    async def revoke_refresh_token(self, token: str) -> None:
        """Invalidate a refresh token."""
        await self._redis.delete(f"{self._redis_prefix}{token}")
