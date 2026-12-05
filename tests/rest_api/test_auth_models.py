"""LoginRequest bounds the login field before it reaches Redis or the database."""

import pytest
from pydantic import ValidationError

from app.rest_api.auth.models import LoginRequest


def test_login_accepts_an_email_length_login() -> None:
    LoginRequest(login="a" * 320, password="x")


def test_login_rejects_a_login_longer_than_an_email_address() -> None:
    with pytest.raises(ValidationError):
        LoginRequest(login="a" * 321, password="x")
