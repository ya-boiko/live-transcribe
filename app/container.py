"""Dependency injection container."""

from urllib.parse import quote

from dependency_injector import containers, providers
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.adapters.orm import SqlAlchemyUnitOfWork
from app.adapters.orm.session_context import get_request_db_session
from app.adapters.security import BcryptPasswordHasher
from app.adapters.speech.vosk import VoskEngine
from app.adapters.views import UserView
from app.service_layer import setup_command_bus
from app.service_layer.services.jwt_token_service import JWTTokenService
from app.service_layer.services.login_throttle import LoginThrottle
from app.service_layer.services.transcription import TranscriptionService

# Packages where dependency-injector resolves Provide[...].
WIRE_PACKAGES: list[str] = ["app.rest_api"]


class Container(containers.DeclarativeContainer):
    """Application dependency injection container."""

    config = providers.Configuration()
    speech_engine = providers.Singleton(VoskEngine, model_path=config.vosk_model_path)

    transcription_service = providers.Factory(
        TranscriptionService, create_recognizer=speech_engine.provided.create_recognizer
    )

    # The password is percent-quoted here and in DatabaseSettings.url alike:
    # an unescaped '@' or '/' would otherwise break URL parsing.
    db_url = providers.Callable(
        lambda db_config: (
            f"postgresql+asyncpg://{db_config['user']}:{quote(db_config['password'], safe='')}"
            f"@{db_config['host']}:{db_config['port']}/{db_config['base']}"
        ),
        db_config=config.database,
    )

    db_engine = providers.Singleton(
        create_async_engine,
        url=db_url,
        echo=config.database.echo,
        pool_size=config.database.pool_size,
        max_overflow=config.database.max_overflow,
        pool_pre_ping=True,
        pool_recycle=1800,
    )

    db_session_factory = providers.Singleton(
        async_sessionmaker,
        bind=db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    db_session = providers.Factory(
        lambda factory: get_request_db_session() or factory(),
        factory=db_session_factory,
    )

    valkey_url = providers.Callable(
        lambda v: (
            f"{'rediss' if v.get('tls') else 'redis'}://"
            + (
                f"{quote(v['user'], safe='')}:{quote(v['password'], safe='')}@"
                if v.get("user") and v.get("password")
                else f":{quote(v['password'], safe='')}@"
                if v.get("password")
                else ""
            )
            + f"{v['host']}:{v['port']}/{v['db']}"
        ),
        v=config.valkey,
    )

    redis_client = providers.Singleton(
        Redis.from_url,
        url=valkey_url,
        decode_responses=config.valkey.decode_responses,
    )

    jwt_token_service = providers.Singleton(
        JWTTokenService,
        secret_key=config.jwt.secret_key,
        algorithm=config.jwt.algorithm,
        access_token_expire_minutes=config.jwt.access_token_expire_minutes,
        refresh_token_expire_days=config.jwt.refresh_token_expire_days,
        redis_prefix=config.jwt.refresh_token_redis_prefix,
        redis_client=redis_client,
    )

    login_throttle = providers.Singleton(
        LoginThrottle,
        redis_client=redis_client,
        max_attempts=config.jwt.login_max_attempts,
        window_seconds=config.jwt.login_window_seconds,
    )

    user_view = providers.Factory(UserView, session=db_session)

    uow = providers.Factory(
        SqlAlchemyUnitOfWork,
        session_factory=db_session_factory,
    )

    password_hasher = providers.Singleton(
        BcryptPasswordHasher, rounds=config.jwt.password_hash_rounds
    )

    command_bus = providers.Singleton(
        setup_command_bus, uow_factory=uow.provider, password_hasher=password_hasher
    )


def wire_container(container: Container) -> None:
    """Wire the container to application packages."""
    container.wire(packages=WIRE_PACKAGES)
