"""Request and response models for authentication."""

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Credentials; login is either an email or a username."""

    # 320 is the maximum length of an email address, and login accepts one.
    # Without a cap, an anonymous request could plant an unboundedly large
    # key -- with a real TTL -- in the same Redis that holds refresh
    # tokens, before any authentication check runs: the rate limiter meant
    # to close one abuse vector would have opened another.
    login: str = Field(description="Email or username", max_length=320)
    password: str


class RefreshRequest(BaseModel):
    """A previously issued refresh token."""

    refresh_token: str


class TokenPair(BaseModel):
    """A freshly issued pair of tokens."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class LogoutResponse(BaseModel):
    """Result of revoking a refresh token."""

    revoked: bool
