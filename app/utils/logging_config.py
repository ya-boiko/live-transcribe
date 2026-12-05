"""Logging configuration for the application."""

import logging
import sys

from app.settings import Settings


def setup_logging(settings: Settings) -> None:
    """Configure application logging based on settings.

    Args:
        settings: Application settings with logging configuration
    """
    # Get log level from settings
    log_level_name = settings.logging.log_level.upper()
    log_level = getattr(logging, log_level_name, logging.INFO)

    # Configure root logger
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,  # Override any existing configuration
    )

    # Reduce noise from third-party libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def get_logger(name: str | None = None) -> logging.Logger:
    """Get a logger instance for a module.

    Args:
        name: Logger name (usually __name__). If None, returns root logger.

    Returns:
        Configured logger instance

    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("User logged in", extra={"user_id": 123})
    """
    return logging.getLogger(name)
