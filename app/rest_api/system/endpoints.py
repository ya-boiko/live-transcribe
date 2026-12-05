"""System endpoints."""

from fastapi import APIRouter, Request

from app.domain.exceptions import NotFoundError
from app.rest_api.response_envelope import Envelope

from .models import HealthResponse, SentryResponse

router = APIRouter(tags=["System"], prefix="/api/system")


@router.get("/health")
def health() -> Envelope[HealthResponse, None]:
    """Health check."""
    return Envelope(data=HealthResponse(status="healthy"))


@router.get("/sentry", responses={404: {}, 500: {}})
def sentry(request: Request) -> Envelope[SentryResponse, None]:
    """Sentry / GlitchTip check — raises an exception on purpose.

    Available only when the application runs with ``app.debug`` enabled;
    otherwise it answers 404, so a deployed service does not publish a
    handle that is guaranteed to fail the request.
    """
    if not request.app.debug:
        raise NotFoundError("Not found")

    def localfunc(*args):
        local_var = "local variable"  # noqa: F841
        raise Exception("Sentry is integrated.")

    localfunc("func_arg1", "func_arg2", 1)
    return Envelope(data=SentryResponse(result="You shouldn't be seeing this"))
