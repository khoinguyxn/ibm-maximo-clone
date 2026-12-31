from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, make_url
from testcontainers.community.postgres import PostgresContainer

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def alembic_config(path: str = "alembic.ini") -> Config:
    ini_path = Path(path)
    if not ini_path.is_absolute():
        ini_path = PROJECT_ROOT / ini_path
    return Config(str(ini_path))


@pytest.fixture(scope="function")
def postgres_container() -> Iterator[PostgresContainer]:
    container = PostgresContainer("postgres:19-alpine", driver="psycopg")
    container.start()
    try:
        yield container
    finally:
        container.stop()


@pytest.fixture(scope="function")
def owner_url(postgres_container: PostgresContainer, monkeypatch: pytest.MonkeyPatch) -> str:
    url = postgres_container.get_connection_url()
    monkeypatch.setenv("MIGRATION_DATABASE_URL", url)
    command.upgrade(alembic_config("alembic.ini"), "head")
    return url


@pytest.fixture(scope="function")
def app_url(owner_url: str) -> str:
    return (
        make_url(owner_url)
        .set(username="app_role", password="app_password")
        .render_as_string(hide_password=False)
    )


@pytest.fixture(scope="function")
def owner_engine(owner_url: str) -> Iterator[Engine]:
    engine = create_engine(owner_url)
    try:
        yield engine
    finally:
        engine.dispose()
