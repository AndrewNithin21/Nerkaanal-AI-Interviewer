"""Agreed seam: Alembic migrations against real Postgres."""

import asyncio

from alembic import command
from conftest import alembic_config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


def test_migrations_upgrade_downgrade_and_match_the_models(postgres_url: str) -> None:
    async def prepare() -> None:
        engine = create_async_engine(postgres_url, isolation_level="AUTOCOMMIT")
        async with engine.connect() as connection:
            await connection.execute(text("CREATE DATABASE migration_test"))
        await engine.dispose()

    asyncio.run(prepare())
    url = postgres_url.rsplit("/", 1)[0] + "/migration_test"
    config = alembic_config(url)

    command.upgrade(config, "head")
    command.downgrade(config, "-1")
    command.upgrade(config, "head")
    command.check(config)
