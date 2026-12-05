"""Integration test fixtures: PostgreSQL via testcontainers."""

from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from testcontainers.community.postgres import PostgresContainer
from testcontainers.community.redis import RedisContainer

from app.adapters.orm import bind_mappers
from app.adapters.orm.tables import metadata


def pytest_collection_modifyitems(items):
    """Everything in this directory needs Docker — mark it automatically."""
    for item in items:
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)


@pytest.fixture(scope="session")
def postgres_container():
    """Start a PostgreSQL container for the test session."""
    with PostgresContainer("postgres:16-alpine") as pg:
        yield pg


@pytest.fixture(scope="session")
def postgres_url(postgres_container):
    """Build the asyncpg connection URL from the running container."""
    host = postgres_container.get_container_host_ip()
    port = postgres_container.get_exposed_port(5432)
    user = postgres_container.username
    password = postgres_container.password
    dbname = postgres_container.dbname
    return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{dbname}"


@pytest_asyncio.fixture(scope="session")
async def async_engine(postgres_url):
    """Create the engine and schema once per session."""
    bind_mappers()
    engine = create_async_engine(postgres_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(metadata.drop_all)
    await engine.dispose()


@pytest.fixture(scope="session")
def session_factory(async_engine):
    """Session factory bound to the test engine."""
    return async_sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture
async def db_session(session_factory) -> AsyncGenerator[AsyncSession]:
    """Per-test session that rolls back afterwards."""
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest.fixture(scope="session")
def redis_container():
    """Start a throwaway Redis for the test session."""
    with RedisContainer("redis:7-alpine") as container:
        yield container


@pytest.fixture(scope="session")
def redis_host_port(redis_container) -> tuple[str, str]:
    """Host and port of the test Redis."""
    return (
        redis_container.get_container_host_ip(),
        str(redis_container.get_exposed_port(6379)),
    )


@pytest_asyncio.fixture(autouse=True)
async def _clean_committed_rows(session_factory) -> AsyncGenerator[None]:
    """Delete rows that committing tests leave behind, after every test.

    Most tests here use the rollback-based ``db_session`` fixture, but some
    exercise handlers that commit for real against the same session-scoped
    database. Without this, committed rows outlive their test and leak into
    sibling modules, making the suite order-dependent.
    """
    yield
    async with session_factory() as session:
        for table in reversed(metadata.sorted_tables):
            await session.execute(delete(table))
        await session.commit()


@pytest_asyncio.fixture(autouse=True)
async def _clean_redis(redis_host_port: tuple[str, str]) -> AsyncGenerator[None]:
    """Flush the test Redis after every test.

    Login-attempt counters and refresh tokens both live here, keyed by login
    or by token. A counter left behind carries into the next test that
    happens to use the same login and starts failing requests the test
    expects to succeed -- and it does so silently, since nothing about a
    login test looks connected to rate limiting. Same disease as
    ``_clean_committed_rows`` above, different database: flush the whole
    Redis rather than only ``login_attempts:*`` keys, so no test's tokens
    outlive it either.
    """
    yield
    host, port = redis_host_port
    client = Redis(host=host, port=int(port))
    try:
        await client.flushdb()
    finally:
        await client.aclose()
