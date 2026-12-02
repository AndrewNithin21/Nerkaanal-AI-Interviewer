"""Real Postgres and Redis for integration tests (needs Docker)."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from testcontainers.community.postgres import PostgresContainer
from testcontainers.community.redis import RedisContainer

from nerkaanal_api.settings import Settings


def alembic_config(url: str) -> Config:
    config = Config(Path(__file__).parents[1] / "alembic.ini")
    config.attributes["url"] = url
    return config


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    with PostgresContainer("pgvector/pgvector:pg16", driver="asyncpg") as postgres:
        yield postgres.get_connection_url()


@pytest.fixture(scope="session")
def redis_url() -> Iterator[str]:
    with RedisContainer("redis:8-alpine") as redis:
        yield f"redis://{redis.get_container_host_ip()}:{redis.get_exposed_port(6379)}/0"


@pytest.fixture(scope="session")
def settings(postgres_url: str, redis_url: str) -> Settings:
    command.upgrade(alembic_config(postgres_url), "head")
    return Settings(
        _env_file=None,  # tests ignore the developer's .env
        app_env="test",
        database_url=postgres_url,
        redis_url=redis_url,
        mock_providers=True,
    )
