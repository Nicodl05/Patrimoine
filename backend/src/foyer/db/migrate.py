"""Apply Alembic migrations programmatically."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine


def migrations_dir() -> Path:
    """Locate migration scripts: inside the wheel, or backend/alembic in a checkout."""
    packaged = Path(__file__).parent / "migrations"
    if packaged.is_dir():
        return packaged
    return Path(__file__).parents[3] / "alembic"


def upgrade(engine: Engine, revision: str = "head") -> None:
    """Upgrade the database, to the latest revision by default."""
    config = Config()
    config.set_main_option("script_location", str(migrations_dir()).replace("%", "%%"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)
