"""Export, verify and restore.

Plaintext only ever exists in a private temporary directory inside the data
directory, removed on every exit path.

Plaintext layout: manifest length (u32), JSON manifest, SQLite file.
"""

import json
import os
import shutil
import sqlite3
import struct
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path

from foyer.backup import container, database
from foyer.backup.errors import BackupError
from foyer.clock import Clock, utc_now
from foyer.config import Settings
from foyer.db.lock import data_lock

WORK_PREFIX = ".backup-tmp-"
STALE_SECONDS = 3600
MAX_BACKUP_BYTES = 512 * 1024 * 1024
PRE_RESTORE_SUFFIX = ".pre-restore"
_SIDECARS = ("-wal", "-shm", "-journal")
_LENGTH = struct.Struct(">I")


@dataclass(frozen=True)
class Manifest:
    """What the backup claims to contain."""

    revision: str
    counts: dict[str, int]
    app_version: str
    created_at: str
    demo: bool = False  # absent from older backups, all of them of real data


@contextmanager
def _workdir(data_dir: Path) -> Iterator[Path]:
    # A killed process cannot clean up: drop old plaintext leftovers first.
    for stale in data_dir.glob(f"{WORK_PREFIX}*"):
        if time.time() - stale.stat().st_mtime > STALE_SECONDS:
            shutil.rmtree(stale, ignore_errors=True)
    with tempfile.TemporaryDirectory(prefix=WORK_PREFIX, dir=data_dir) as path:
        yield Path(path)


def _fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_backup(target: Path, blob: bytes) -> None:
    """Atomically write `target`, refusing to overwrite anything but a backup."""
    if target.exists():
        with target.open("rb") as handle:
            if handle.read(len(container.MAGIC)) != container.MAGIC:
                raise BackupError("the target exists and is not a backup: not overwriting it")
    with tempfile.TemporaryDirectory(prefix=WORK_PREFIX, dir=target.parent) as scratch:
        partial = Path(scratch) / "backup"
        database.create_private_file(partial, blob)
        os.replace(partial, target)
    _fsync_dir(target.parent)


def export_backup(
    settings: Settings, target: Path, passphrase: str, clock: Clock = utc_now
) -> Manifest:
    """Write an encrypted snapshot of the live database. The app may be running."""
    with data_lock(settings.data_dir):
        if not settings.database_path.is_file():
            raise BackupError("there is no database to back up")
        with _workdir(settings.data_dir) as work:
            copy = work / "snapshot.db"
            database.snapshot(settings.database_path, copy)
            with database.connect(copy) as connection:
                manifest = Manifest(
                    revision=database.revision(connection),
                    counts=database.table_counts(connection),
                    app_version=version("foyer"),
                    created_at=clock().isoformat(timespec="seconds"),
                    demo=settings.demo,
                )
            header = json.dumps(asdict(manifest), sort_keys=True).encode()
            plaintext = _LENGTH.pack(len(header)) + header + copy.read_bytes()
        _write_backup(target, container.encrypt(plaintext, passphrase))
    return manifest


def _split(plaintext: bytes) -> tuple[Manifest, bytes]:
    try:
        (size,) = _LENGTH.unpack_from(plaintext)
        end = _LENGTH.size + size
        manifest = Manifest(**json.loads(plaintext[_LENGTH.size : end]))
    except (struct.error, ValueError, TypeError):
        raise BackupError("the backup manifest is unreadable") from None
    return manifest, plaintext[end:]


def _read_backup(source: Path, passphrase: str, *, demo: bool) -> tuple[Manifest, bytes]:
    """Read, authenticate and decrypt the whole file in memory; the mode must match."""
    with source.open("rb") as handle:
        blob = handle.read(MAX_BACKUP_BYTES + 1)
    if len(blob) > MAX_BACKUP_BYTES:
        raise BackupError("the backup is too large")
    manifest, content = _split(container.decrypt(blob, passphrase))
    if manifest.demo is not demo:
        raise BackupError("demo and real backups cannot be mixed: check FOYER_DEMO")
    return manifest, content


def _rebuild(manifest: Manifest, content: bytes, work: Path) -> Path:
    """Check the database, migrate it to the current schema and purge access rows."""
    path = work / "restored.db"
    database.create_private_file(path, content)
    try:
        found = database.check(path, work)
        with database.connect(path) as connection:
            counts = database.table_counts(connection)
        if found != manifest.revision or counts != manifest.counts:
            raise BackupError("the database does not match the backup manifest")
        database.upgrade(path)
        database.check(path, work)
        database.purge_access(path)
    except sqlite3.Error:
        raise BackupError("the backup does not contain a usable database") from None
    return path


def verify_backup(settings: Settings, source: Path, passphrase: str) -> Manifest:
    """Run the restore checks on a temporary database, then delete it."""
    manifest, content = _read_backup(source, passphrase, demo=settings.demo)
    with data_lock(settings.data_dir), _workdir(settings.data_dir) as work:
        _rebuild(manifest, content, work)
    return manifest


def _keep_previous(live: Path, work: Path) -> None:
    """Save the current database as `<name>.pre-restore`."""
    kept = live.with_name(live.name + PRE_RESTORE_SUFFIX)
    for suffix in ("", *_SIDECARS):
        kept.with_name(kept.name + suffix).unlink(missing_ok=True)
    copy = work / "previous.db"
    try:
        database.snapshot(live, copy)
    except sqlite3.Error:
        # Damaged database: keep the raw files, the WAL may hold recent writes.
        for suffix in ("", "-wal"):
            source = live.with_name(live.name + suffix)
            if source.is_file():
                raw = work / f"raw{suffix}"
                database.create_private_file(raw, source.read_bytes())
                os.replace(raw, kept.with_name(kept.name + suffix))
    else:
        os.replace(copy, kept)


def restore_backup(settings: Settings, source: Path, passphrase: str) -> Manifest:
    """Replace the live database. Requires every other process to be stopped.

    Nothing is written before the authentication tag has been verified, and the
    live database is untouched unless every check passes.
    """
    manifest, content = _read_backup(source, passphrase, demo=settings.demo)
    live = settings.database_path
    with data_lock(settings.data_dir, exclusive=True), _workdir(settings.data_dir) as work:
        restored = _rebuild(manifest, content, work)
        if live.is_file():
            _keep_previous(live, work)
        _fsync_dir(live.parent)
        # A leftover WAL would be replayed over the new file.
        for suffix in _SIDECARS:
            live.with_name(live.name + suffix).unlink(missing_ok=True)
        os.replace(restored, live)
        _fsync_dir(live.parent)
    return manifest
