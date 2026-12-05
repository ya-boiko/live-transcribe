"""Shared FastAPI dependencies."""

from uuid import UUID

import jwt
from dependency_injector.wiring import Provide, inject
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.adapters.views import UserView
from app.adapters.views.dto import UserDTO
from app.domain.exceptions import UnauthorizedError
from app.service_layer.services.jwt_token_service import JWTTokenService

# auto_error=False on purpose: FastAPI's own 403 would bypass the single error
# shape every other failure in this application answers with.
_bearer = HTTPBearer(auto_error=False)


@inject
async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    tokens: JWTTokenService = Depends(Provide["jwt_token_service"]),
    users: UserView = Depends(Provide["user_view"]),
) -> UserDTO:
    """Resolve the caller from a Bearer access token.

    Raises:
        UnauthorizedError: when the header is missing, the token is invalid,
            it is not an access token, or the user no longer exists.
    """
    if credentials is None:
        raise UnauthorizedError("Not authenticated")

    try:
        payload = tokens.decode_access_token(credentials.credentials)
    except jwt.InvalidTokenError as error:
        raise UnauthorizedError("Invalid or expired token") from error

    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type")

    user = await users.get_by_id(UUID(payload["sub"]))
    if user is None or not user.is_active:
        raise UnauthorizedError("Invalid or expired token")

    return user
