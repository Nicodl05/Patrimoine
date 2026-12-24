"""Snapshot, inspect and sanitise SQLite files.

A database coming out of a backup is untrusted until `check` has passed.
"""

import os
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from alembic.script import ScriptDirectory

from foyer.backup.errors import BackupError
from foyer.db import engine, migrate

VERSION_TABLE = "alembic_version"
# Rows that would let someone back in, or lock someone out, after a restore.
PURGED_TABLES = ("sessions", "login_attempts")

Schema = set[tuple[str, str, str, str]]


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    """Open an existing database in autocommit mode, not trusting its schema."""
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=rw", uri=True, timeout=5)
    with closing(connection):
        connection.isolation_level = None
        connection.execute("PRAGMA trusted_schema=OFF")
        connection.execute("PRAGMA cell_size_check=ON")
        connection.execute("PRAGMA foreign_keys=ON")
        yield connection


def create_private_file(path: Path, data: bytes | memoryview = b"") -> None:
    """Create a new file readable by its owner only, and flush it to disk."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def snapshot(source: Path, target: Path) -> None:
    """Consistent copy, WAL content included. `target` is created with mode 0600."""
    create_private_file(target)  # VACUUM INTO accepts an existing empty file
    with connect(source) as connection:
        connection.execute("VACUUM INTO ?", (str(target),))


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def schema(connection: sqlite3.Connection) -> Schema:
    rows = connection.execute("SELECT type, name, tbl_name, sql FROM sqlite_master")
    return {(kind, name, table, " ".join((sql or "").split())) for kind, name, table, sql in rows}


def table_counts(connection: sqlite3.Connection) -> dict[str, int]:
    names = [
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    return {
        name: connection.execute(
            f"SELECT count(*) FROM {_quote(name)}"  # noqa: S608  # quoted identifier
        ).fetchone()[0]
        for name in names
    }


def revision(connection: sqlite3.Connection) -> str:
    is_table = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (VERSION_TABLE,)
    ).fetchone()
    rows = (
        connection.execute("SELECT version_num FROM alembic_version").fetchall() if is_table else []
    )
    if len(rows) != 1 or not isinstance(rows[0][0], str):
        raise BackupError("the database has no single schema revision")
    return str(rows[0][0])


def known_revisions() -> set[str]:
    return {
        script.revision for script in ScriptDirectory(migrate.migrations_dir()).walk_revisions()
    }


def upgrade(path: Path, target: str = "head") -> None:
    """Run migrations up to `target` on a database file."""
    db_engine = engine.make_engine(path, trusted_schema=False)
    try:
        migrate.upgrade(db_engine, target)
    finally:
        db_engine.dispose()


def expected_schema(target: str, workdir: Path) -> Schema:
    """Schema this code produces at a revision."""
    with tempfile.TemporaryDirectory(dir=workdir) as scratch:
        path = Path(scratch) / "expected.db"
        upgrade(path, target)
        with connect(path) as connection:
            return schema(connection)


def check(path: Path, workdir: Path) -> str:
    """Verify schema and integrity; return the revision.

    The schema is compared first: nothing else runs against unknown triggers, views,
    indexes or virtual tables.
    """
    with connect(path) as connection:
        found = revision(connection)
        if found not in known_revisions():
            raise BackupError(
                "unknown schema revision: the backup is from a newer version", "newer"
            )
        if schema(connection) != expected_schema(found, workdir):
            raise BackupError("the database schema is not the expected one")
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise BackupError("the database failed its integrity check")
        if connection.execute("PRAGMA foreign_key_check").fetchall():
            raise BackupError("the database has broken references")
    return found


def purge_access(path: Path) -> None:
    """Delete sessions and login attempts; leave a single file."""
    with connect(path) as connection:
        connection.execute("PRAGMA secure_delete=ON")
        for table in PURGED_TABLES:
            connection.execute(f"DELETE FROM {_quote(table)}")  # noqa: S608  # constants
        connection.execute("PRAGMA journal_mode=DELETE")  # the app switches back to WAL
