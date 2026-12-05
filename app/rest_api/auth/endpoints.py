"""Authentication endpoints."""

import asyncio
from uuid import UUID

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends

from app.adapters.orm.unit_of_work import SqlAlchemyUnitOfWork
from app.adapters.views.dto import UserDTO
from app.domain.exceptions import UnauthorizedError
from app.rest_api.dependencies import get_current_user
from app.rest_api.response_envelope import Envelope
from app.service_layer.core import AbstractPasswordHasher
from app.service_layer.services.jwt_token_service import JWTTokenService
from app.service_layer.services.login_throttle import LoginThrottle

from .models import LoginRequest, LogoutResponse, RefreshRequest, TokenPair

router = APIRouter(tags=["Auth"], prefix="/api/auth")

_dummy_password_hash: str | None = None


async def _dummy_hash(hasher: AbstractPasswordHasher) -> str:
    """A hash to verify against when the login is unknown.

    Computed once and cached: verifying costs the same as for a real user,
    which is the point, but paying it at import time would slow every start.
    Off the event loop, like every other call into the hasher — bcrypt is
    deliberately slow, and this is the one call site that used to skip
    ``to_thread`` and stall the loop for the first unknown login after
    start. A concurrent pair of first misses may both compute and store the
    hash; either result is fine to cache, so no lock is worth adding for it.
    """
    global _dummy_password_hash
    if _dummy_password_hash is None:
        _dummy_password_hash = await asyncio.to_thread(
            hasher.hash, "no-such-user-constant-time-placeholder"
        )
    return _dummy_password_hash


@router.post("/login")
@inject
async def login(
    payload: LoginRequest,
    uow: SqlAlchemyUnitOfWork = Depends(Provide["uow"]),
    tokens: JWTTokenService = Depends(Provide["jwt_token_service"]),
    throttle: LoginThrottle = Depends(Provide["login_throttle"]),
    hasher: AbstractPasswordHasher = Depends(Provide["password_hasher"]),
) -> Envelope[TokenPair, None]:
    """Exchange credentials for a token pair."""
    # Counted by login, not by IP: attributing a request to an IP in a
    # template would mean deciding which proxy headers to trust, and that
    # trust is a property of one specific deployment, not something this
    # boilerplate can know. The trade-off cuts both ways: an attacker who
    # knows a victim's login can spend that login's whole budget and lock
    # the real owner out, and — because the key is the login, an unbounded
    # space — a caller that sends a fresh random login on every request
    # never trips the cap and still burns its quarter second of bcrypt each
    # time. Both costs are accepted for this template; a deployment that
    # needs protection against an anonymous flood should add it upstream,
    # where trusting a client IP is a decision that deployment can make.
    await throttle.check_and_count(payload.login)

    async with uow:
        if uow.users is None:
            raise RuntimeError("Unit of Work is not active")
        user = await uow.users.get_by_login(payload.login)

        # Always spend the cost of one verification, even when the login is
        # unknown: short-circuiting would answer instantly for missing users
        # and slowly for real ones, and that timing difference enumerates
        # accounts just as well as a different error message would.
        hashed = user.password_hash if user else await _dummy_hash(hasher)
        # bcrypt burns roughly a quarter of a second of CPU; on the event loop
        # that would stall every other request for the same time.
        password_ok = await asyncio.to_thread(hasher.verify, payload.password, hashed)

        if user is None or not password_ok:
            raise UnauthorizedError("Invalid credentials")
        if not user.is_active:
            raise UnauthorizedError("Invalid credentials")

        # Authenticated: the attempts spent getting here must not count
        # against this login going forward, or a client that legitimately
        # re-authenticates often would eventually lock itself out.
        await throttle.reset(payload.login)

        access = tokens.create_access_token(user_id=str(user.id), username=user.username)
        refresh = tokens.create_refresh_token()
        await tokens.store_refresh_token(refresh, str(user.id))

    return Envelope(data=TokenPair(access_token=access, refresh_token=refresh))


@router.post("/refresh")
@inject
async def refresh(
    payload: RefreshRequest,
    uow: SqlAlchemyUnitOfWork = Depends(Provide["uow"]),
    tokens: JWTTokenService = Depends(Provide["jwt_token_service"]),
) -> Envelope[TokenPair, None]:
    """Exchange a refresh token for a new pair, spending the old one."""
    user_id = await tokens.consume_refresh_token(payload.refresh_token)
    if user_id is None:
        raise UnauthorizedError("Invalid or expired refresh token")

    async with uow:
        if uow.users is None:
            raise RuntimeError("Unit of Work is not active")
        user = await uow.users.get(UUID(user_id))
        if user is None or not user.is_active:
            raise UnauthorizedError("Invalid or expired refresh token")

        access = tokens.create_access_token(user_id=str(user.id), username=user.username)
        new_refresh = tokens.create_refresh_token()
        await tokens.store_refresh_token(new_refresh, str(user.id))

    return Envelope(data=TokenPair(access_token=access, refresh_token=new_refresh))


@router.post("/logout")
@inject
async def logout(
    payload: RefreshRequest,
    tokens: JWTTokenService = Depends(Provide["jwt_token_service"]),
) -> Envelope[LogoutResponse, None]:
    """Revoke a refresh token."""
    await tokens.revoke_refresh_token(payload.refresh_token)
    return Envelope(data=LogoutResponse(revoked=True))


@router.get("/me")
async def me(user: UserDTO = Depends(get_current_user)) -> Envelope[UserDTO, None]:
    """Return the authenticated user."""
    return Envelope(data=user)
