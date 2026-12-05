"""Response models for system endpoints."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response model."""

    status: str = Field(description="Health status of the service (e.g., 'healthy')")


class SentryResponse(BaseModel):
    """Sentry / GlitchTip response model."""

    result: str = Field(description="Result of the Sentry test operation")
