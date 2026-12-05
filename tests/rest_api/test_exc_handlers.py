"""Domain exceptions map to HTTP codes and a single response shape."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.domain.exceptions import (
    ConflictError,
    DomainException,
    ForbiddenError,
    NotFoundError,
    TooManyRequestsError,
    UnauthorizedError,
    ValidationError,
)
from app.rest_api.exc_handlers import get_exception_handlers


def _app_raising(exc: Exception) -> TestClient:
    app = FastAPI()
    for exc_type, handler in get_exception_handlers().items():
        app.add_exception_handler(exc_type, handler)

    @app.get("/boom")
    def boom():
        raise exc

    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize(
    ("exc", "status_code", "error_code"),
    [
        (ValidationError("bad field"), 400, "validation_error"),
        (UnauthorizedError("no token"), 401, "unauthorized_error"),
        (ForbiddenError("not allowed"), 403, "forbidden_error"),
        (NotFoundError("no such thing"), 404, "not_found_error"),
        (ConflictError("already exists"), 409, "conflict_error"),
        (TooManyRequestsError("slow down"), 429, "too_many_requests_error"),
    ],
)
def test_domain_exception_maps_to_status_and_error_code(exc, status_code, error_code):
    response = _app_raising(exc).get("/boom")

    assert response.status_code == status_code
    assert response.json()["error_code"] == error_code
    assert response.json()["detail"]


def test_validation_error_includes_field_in_detail():
    response = _app_raising(ValidationError("bad field", field="email")).get("/boom")

    assert "email" in response.json()["detail"]


def test_base_domain_exception_maps_to_400():
    response = _app_raising(DomainException("something went wrong")).get("/boom")

    assert response.status_code == 400


def test_subclass_inherits_status_of_its_base():
    class UserNotFound(NotFoundError):
        """Domain-specific error raised when a user is missing."""

    response = _app_raising(UserNotFound("no such user")).get("/boom")

    assert response.status_code == 404
    assert response.json()["error_code"] == "user_not_found"
