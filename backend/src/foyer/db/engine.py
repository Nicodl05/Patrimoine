"""SQLite engine (WAL) with serialized write transactions."""

from pathlib import Path
from typing import Any

from sqlalchemy import Connection, Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

SessionMaker = sessionmaker[Session]


def make_engine(path: Path, *, trusted_schema: bool = True) -> Engine:
    """Create the engine and the data directory.

    Every transaction starts with BEGIN IMMEDIATE, so that read-then-write sequences
    (throttling counters, first-launch setup) cannot interleave. See the SQLAlchemy SQLite
    dialect documentation, "Serializable isolation / Transactional DDL".
    """
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path}", hide_parameters=True)

    @event.listens_for(engine, "connect")
    def _configure(dbapi_connection: Any, _record: object) -> None:
        dbapi_connection.isolation_level = None
        cursor = dbapi_connection.cursor()
        if not trusted_schema:
            cursor.execute("PRAGMA trusted_schema=OFF")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    @event.listens_for(engine, "begin")
    def _begin(connection: Connection) -> None:
        connection.exec_driver_sql("BEGIN IMMEDIATE")

    path.touch(mode=0o600, exist_ok=True)
    return engine


def make_sessionmaker(engine: Engine) -> SessionMaker:
    return sessionmaker(engine, expire_on_commit=False)
