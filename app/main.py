"""Main script."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.routing import Route

from app import rest_api
from app.adapters.orm import bind_mappers
from app.container import Container, wire_container
from app.modules import load_enabled
from app.rest_api.audio import router as audio_router
from app.rest_api.exc_handlers import get_exception_handlers
from app.rest_api.middleware import DbSessionMiddleware
from app.settings import Settings
from app.utils import sentry_init_from_settings, setup_logging


def create_app() -> FastAPI:
    """Creates the application."""
    settings = Settings()

    # Configure logging first, before any other initialization
    setup_logging(settings)

    # Initialize Sentry / GlitchTip before container/middleware so the SDK
    # can wrap incoming requests via the FastAPI integration.
    sentry_init_from_settings(settings)

    container = Container()
    container.config.from_dict(settings.model_dump())

    # Wire the container for dependency injection (before using DI-enabled functions)
    wire_container(container)

    # Initialize ORM mappers (safe to call multiple times)
    bind_mappers()

    # Build the application
    app = build_app(settings)
    app.state.container = container

    # Routers
    app.include_router(rest_api.system_router)
    app.include_router(rest_api.auth_router)

    audio_enabled = "audio" in settings.modules.enabled
    if audio_enabled:
        app.include_router(audio_router)

    plugins = [name for name in settings.modules.enabled if name != "audio"]
    for router in load_enabled(container, plugins):
        app.include_router(router)

    if audio_enabled:
        # Last, HTTP-only: serve the UI at / after all API routes have matched.
        directory = Path(__file__).parent / "rest_api" / "audio" / "static"
        app.router.routes.append(
            Route(
                "/{path:path}",
                StaticFiles(directory=directory, html=True),
                methods=["GET"],
                include_in_schema=False,
            )
        )

    # Add middleware (ASGI order: last added = outermost)
    session_factory = container.db_session_factory()
    app.add_middleware(DbSessionMiddleware, session_factory=session_factory)

    return app


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle application lifespan events (startup and shutdown)."""
    logger = logging.getLogger(__name__)

    logger.info("Application startup complete")

    yield

    # Shutdown
    logger.info("Starting application shutdown...")

    # Cleanup database engine
    logger.info("Disposing database engine...")
    engine = app.state.container.db_engine()
    await engine.dispose()
    logger.info("Database engine disposed")

    # Cleanup Redis client
    logger.info("Closing Redis connection...")
    redis = app.state.container.redis_client()
    await redis.aclose()
    logger.info("Redis connection closed")

    logger.info("Application shutdown complete")


def build_app(settings: Settings) -> FastAPI:
    """Builds the application."""
    app = FastAPI(
        title=settings.app.app_name,
        version=settings.app.app_version,
        debug=settings.app.debug,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # Exception handlers
    exception_handlers = get_exception_handlers()
    for exc, handler in exception_handlers.items():
        app.add_exception_handler(exc, handler)

    return app
