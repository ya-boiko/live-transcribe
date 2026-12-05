"""Migrations must match the metadata they are generated from.

The rest of the suite builds its schema with ``metadata.create_all``, so
nothing else exercises the migration chain at all. Without this test a
hand-edited or forgotten migration drifts from ``tables.py`` unnoticed, and
the drift only surfaces in production.
"""

import asyncio
from collections.abc import Iterator

import pytest
from alembic.autogenerate import compare_metadata
from alembic.command import upgrade
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

from app.adapters.orm import bind_mappers
from app.adapters.orm.tables import metadata


@pytest.fixture
def migrated_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """A database of its own, with the schema built by the migration chain.

    Deliberately not the session-wide container: that one gets its schema from
    ``metadata.create_all``, and migrations must run against an empty database
    to prove anything.
    """
    with PostgresContainer("postgres:16-alpine") as container:
        host = container.get_container_host_ip()
        port = str(container.get_exposed_port(5432))

        # alembic/env.py builds its URL from Settings, so the environment is
        # the only way to point it at this container.
        monkeypatch.setenv("DATABASE__HOST", host)
        monkeypatch.setenv("DATABASE__PORT", port)
        monkeypatch.setenv("DATABASE__USER", container.username)
        monkeypatch.setenv("DATABASE__PASSWORD", container.password)
        monkeypatch.setenv("DATABASE__BASE", container.dbname)
        monkeypatch.setenv("APP__DEBUG", "True")

        upgrade(Config("alembic.ini"), "head")

        yield (
            f"postgresql+asyncpg://{container.username}:{container.password}"
            f"@{host}:{port}/{container.dbname}"
        )


def test_the_migration_chain_matches_the_metadata(migrated_url: str) -> None:
    """Synchronous on purpose: alembic's env.py calls asyncio.run itself."""
    bind_mappers()

    async def differences() -> list:
        engine = create_async_engine(migrated_url)
        try:
            async with engine.connect() as connection:
                return await connection.run_sync(
                    lambda sync_connection: compare_metadata(
                        MigrationContext.configure(sync_connection), metadata
                    )
                )
        finally:
            await engine.dispose()

    found = asyncio.run(differences())

    assert found == [], f"Migrations drifted from tables.py: {found}"
