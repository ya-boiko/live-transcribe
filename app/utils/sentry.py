"""Sentry/GlitchTip initialization."""

import logging
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration

from app.settings import Settings

logger = logging.getLogger(__name__)

# Per-field cap. SQLAlchemy includes the full SQL statement in the exception
# message, which for a 70k-bind-param INSERT exceeds 1 MB and trips Sentry's /
# GlitchTip's event size limit (events get silently dropped).
_MAX_EXCEPTION_MESSAGE_LEN = 5000
_TRUNCATION_SUFFIX = "... [truncated]"


def _truncate_exception_messages(event: dict, _hint: dict) -> dict:
    """Cap each exception value's ``value`` field to keep the event payload small."""
    exception = event.get("exception")
    if not isinstance(exception, dict):
        return event
    for value in exception.get("values", []) or []:
        msg = value.get("value")
        if isinstance(msg, str) and len(msg) > _MAX_EXCEPTION_MESSAGE_LEN:
            value["value"] = msg[:_MAX_EXCEPTION_MESSAGE_LEN] + _TRUNCATION_SUFFIX
    return event


def init(
    *,
    dsn: str,
    environment: str,
    traces_sample_rate: float,
    release: str | None = None,
    before_send: Any = _truncate_exception_messages,
) -> None:
    """Initialize Sentry / GlitchTip from explicit values.

    A no-op when ``dsn`` is empty — keeps local dev silent.
    """
    if not dsn:
        logger.info("sentry.disabled (no DSN configured)")
        return
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        traces_sample_rate=traces_sample_rate,
        release=release or None,
        integrations=[FastApiIntegration(), StarletteIntegration()],
        before_send=before_send,
    )
    logger.info(
        "sentry.initialized environment=%s has_release=%s",
        environment,
        bool(release),
    )


def init_from_settings(settings: Settings) -> None:
    """Initialize Sentry from settings (no DI required).

    Use this in worker/scheduler/consumer processes where the DI container is
    not available.
    """
    s = settings.sentry
    init(
        dsn=s.dsn,
        environment=s.environment,
        traces_sample_rate=s.traces_sample_rate,
        release=s.release or None,
    )
