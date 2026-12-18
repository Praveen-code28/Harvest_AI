"""Alembic startup and migration helpers.

Fresh databases run every revision. Databases created by the pre-Alembic MVP are
stamped at the baseline revision (their schema already matches it), then upgraded
without deleting or recreating application tables.
"""
from pathlib import Path
from typing import Optional

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import settings

BASELINE_REVISION = "769fd4c1c4dd"
ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def migration_config(database_url: str) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["database_url"] = database_url
    return config


def upgrade_database(database_url: str, revision: str = "head") -> None:
    command.upgrade(migration_config(database_url), revision)


def migrate_database(database_url: Optional[str] = None) -> None:
    url = database_url or settings.DATABASE_URL
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args)
    try:
        tables = set(inspect(engine).get_table_names())
        config = migration_config(url)
        if "alembic_version" not in tables and "users" in tables:
            # Legacy MVP schema, created with Base.metadata.create_all().
            command.stamp(config, BASELINE_REVISION)
        command.upgrade(config, "head")
    finally:
        engine.dispose()
