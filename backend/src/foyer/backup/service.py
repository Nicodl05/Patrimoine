"""Export, verify and restore.

Plaintext only ever exists in a private temporary directory inside the data
directory, removed on every exit path.

Plaintext layout: manifest length (u32), JSON manifest, SQLite file.
"""

import json
import logging
import os
import shutil
import sqlite3
import struct
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from foyer.backup import container, content_rules, database
from foyer.backup.errors import BackupError
from foyer.clock import Clock, utc_now
from foyer.config import Settings
from foyer.db.lock import DataLock, LockError, data_lock

WORK_PREFIX = ".backup-tmp-"
STALE_SECONDS = 3600
MAX_BACKUP_BYTES = 512 * 1024 * 1024
PRE_RESTORE_SUFFIX = ".pre-restore"
_SIDECARS = ("-wal", "-shm", "-journal")
PRE_RESTORE_RETENTION_SECONDS = 7 * 24 * 3600
PRE_RESTORE_MAX_COPIES = 3
_LENGTH = struct.Struct(">I")

logger = logging.getLogger("foyer.backup")


@dataclass(frozen=True)
class Manifest:
    """What the backup claims to contain."""

    revision: str
    counts: dict[str, int]
    app_version: str
    created_at: str
    demo: bool = False  # absent from older backups, all of them of real data


def _remove_workdirs(data_dir: Path, *, older_than: float) -> None:
    for stale in data_dir.glob(f"{WORK_PREFIX}*"):
        try:
            age = time.time() - stale.stat().st_mtime
        except FileNotFoundError:  # removed meanwhile by another operation
            continue
        if age >= older_than:
            shutil.rmtree(stale, ignore_errors=True)


def remove_stale_workdirs(directory: Path) -> None:
    """Drop the scratch directories a killed process left in `directory`."""
    _remove_workdirs(directory, older_than=STALE_SECONDS)


def cleanup_leftovers(database_path: Path, lock: DataLock) -> None:
    """At startup: drop plaintext work directories and expired pre-restore copies."""
    data_dir = database_path.parent
    try:
        with lock.exclusive():  # nobody else is working: every directory is a leftover
            _remove_workdirs(data_dir, older_than=0)
    except LockError:
        _remove_workdirs(data_dir, older_than=STALE_SECONDS)
    for kept in data_dir.glob(f"{database_path.name}{PRE_RESTORE_SUFFIX}*"):
        if time.time() - kept.stat().st_mtime > PRE_RESTORE_RETENTION_SECONDS:
            kept.unlink(missing_ok=True)


@contextmanager
def _workdir(data_dir: Path) -> Iterator[Path]:
    # A killed process cannot clean up: drop old plaintext leftovers first.
    _remove_workdirs(data_dir, older_than=STALE_SECONDS)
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


def create_backup(
    settings: Settings, passphrase: str, clock: Clock = utc_now
) -> tuple[Manifest, bytes]:
    """Encrypted snapshot of the live database, in memory. The app may be running."""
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
        return manifest, container.encrypt(plaintext, passphrase)


def export_backup(
    settings: Settings, target: Path, passphrase: str, clock: Clock = utc_now
) -> Manifest:
    """Write an encrypted snapshot of the live database to `target`."""
    manifest, blob = create_backup(settings, passphrase, clock)
    with data_lock(settings.data_dir):
        _write_backup(target, blob)
    return manifest


def _split(plaintext: bytes) -> tuple[Manifest, memoryview]:
    try:
        (size,) = _LENGTH.unpack_from(plaintext)
        end = _LENGTH.size + size
        manifest = Manifest(**json.loads(plaintext[_LENGTH.size : end]))
    except (struct.error, ValueError, TypeError):
        raise BackupError("the backup manifest is unreadable") from None
    return manifest, memoryview(plaintext)[end:]


def open_backup(blob: bytes, passphrase: str, *, demo: bool) -> tuple[Manifest, memoryview]:
    """Authenticate and decrypt a backup held in memory; the mode must match."""
    manifest, content = _split(container.decrypt(blob, passphrase))
    if manifest.demo is not demo:
        raise BackupError("demo and real backups cannot be mixed: check FOYER_DEMO", "mode")
    return manifest, content


def _read_backup(source: Path, passphrase: str, *, demo: bool) -> tuple[Manifest, memoryview]:
    size = source.stat().st_size
    if size > MAX_BACKUP_BYTES:
        raise BackupError("the backup is too large", "too_large")
    with source.open("rb") as handle:
        blob = handle.read(size + 1)  # read() allocates what it is asked for
    if len(blob) > size:
        raise BackupError("the backup changed while being read")
    return open_backup(blob, passphrase, demo=demo)


def _rebuild(manifest: Manifest, content: memoryview, work: Path) -> Path:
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
        with database.connect(path) as connection:
            content_rules.check(connection)
        database.purge_access(path)
    except (sqlite3.Error, SQLAlchemyError):
        raise BackupError("the backup does not contain a usable database") from None
    return path


def verify_backup(settings: Settings, source: Path, passphrase: str) -> Manifest:
    """Run the restore checks on a temporary database, then delete it."""
    manifest, content = _read_backup(source, passphrase, demo=settings.demo)
    with data_lock(settings.data_dir), _workdir(settings.data_dir) as work:
        _rebuild(manifest, content, work)
    return manifest


@dataclass(frozen=True)
class _Previous:
    """The saved copy of the database being replaced."""

    path: Path
    raw: bool  # damaged database: its files as they were


def _fsync_file(path: Path) -> None:
    with path.open("rb") as handle:
        os.fsync(handle.fileno())


def _copy_private(source: Path, target: Path) -> None:
    """Durable copy readable by its owner only, without holding the file in memory."""
    database.create_private_file(target)
    shutil.copyfile(source, target)
    _fsync_file(target)


def _keep_previous(live: Path, work: Path) -> _Previous:
    """Save the current database as `<name>.pre-restore-<timestamp>`."""
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    kept = live.with_name(f"{live.name}{PRE_RESTORE_SUFFIX}-{stamp}")
    copy = work / "previous.db"
    try:
        database.snapshot(live, copy)
    except sqlite3.OperationalError:
        raise  # locked, disk full, I/O: not a damaged database, abort
    except sqlite3.DatabaseError:
        # Damaged database: keep the raw files, the WAL may hold recent writes.
        for suffix in ("", "-wal"):
            source = live.with_name(live.name + suffix)
            if source.is_file():
                raw = work / f"raw{suffix}"
                _copy_private(source, raw)
                os.replace(raw, kept.with_name(kept.name + suffix))
        return _Previous(kept, raw=True)
    _fsync_file(copy)
    os.replace(copy, kept)
    return _Previous(kept, raw=False)


def _purge_previous(previous: _Previous) -> None:
    """Remove sessions from the saved copy. A damaged one is left untouched."""
    if previous.raw or not previous.path.is_file():
        return
    try:
        database.purge_access(previous.path)
    except (OSError, sqlite3.Error):
        logger.warning("the pre-restore copy could not be purged")


def _discard_previous(kept: Path) -> None:
    """Delete a saved copy and its sidecars."""
    for suffix in ("", *_SIDECARS):
        kept.with_name(kept.name + suffix).unlink(missing_ok=True)


def _prune_previous(live: Path, latest: Path) -> None:
    """Keep `latest` and the newest other copies, up to the limit. Never raises OSError."""
    try:
        older = sorted(  # the timestamp in the name sorts chronologically
            (
                path
                for path in live.parent.glob(f"{live.name}{PRE_RESTORE_SUFFIX}-*")
                if path != latest and not path.name.endswith(_SIDECARS)
            ),
            reverse=True,
        )
        for path in older[PRE_RESTORE_MAX_COPIES - 1 :]:
            _discard_previous(path)
    except OSError:
        logger.warning("old pre-restore copies could not be removed")


def _checkpoint(live: Path) -> None:
    """Fold the WAL into the database file, so that removing the sidecars loses nothing."""
    try:
        with database.connect(live) as connection:
            busy = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]
    except sqlite3.OperationalError:
        raise
    except sqlite3.DatabaseError:
        return  # damaged: the raw files have been kept
    if busy:
        raise BackupError("the database is in use", "busy")


def _remove_sidecars(live: Path) -> None:
    for suffix in _SIDECARS:
        live.with_name(live.name + suffix).unlink(missing_ok=True)


def _put_previous_back(live: Path, previous: _Previous) -> None:
    """Atomic renames only, the database file first: no space nor memory needed."""
    kept = previous.path
    _remove_sidecars(live)
    os.replace(kept, live)
    wal = kept.with_name(kept.name + "-wal")
    if wal.is_file():
        os.replace(wal, live.with_name(live.name + "-wal"))
    _fsync_dir(live.parent)


def _install(restored: Path, live: Path, work: Path, reopen: Callable[[], None]) -> None:
    """Swap a checked database in. No connection to `live` may be open.

    The previous database is kept, and put back if `reopen` fails on the new one.

    Raises:
        BackupError: with reason "unknown" if the previous state could not be restored.
    """
    previous = None
    if live.is_file():
        previous = _keep_previous(live, work)
        try:
            _fsync_dir(live.parent)
            _checkpoint(live)
        except BaseException:
            # The live database is untouched: the unpurged copy is only a liability.
            _discard_previous(previous.path)
            raise
    swapped = False
    try:
        # A leftover WAL would be replayed over the new file.
        _remove_sidecars(live)
        os.replace(restored, live)
        swapped = True
        _fsync_dir(live.parent)
        reopen()
    except BaseException as failure:
        if previous is None:
            if swapped:
                raise BackupError("the new database may be incomplete", "unknown") from failure
        elif swapped or previous.raw:  # otherwise the live file has not changed
            try:
                _put_previous_back(live, previous)
            except Exception as exc:  # whatever it is, the state is not known
                raise BackupError("the rollback failed", "unknown") from exc
        if previous is not None:
            _purge_previous(previous)
        raise
    if previous is not None:
        _purge_previous(previous)
        _prune_previous(live, previous.path)


class StagedRestore:
    """A checked database waiting in a private directory to replace the live one."""

    def __init__(self, settings: Settings, manifest: Manifest, content: memoryview) -> None:
        self.manifest = manifest
        self._live = settings.database_path
        self._scratch = tempfile.TemporaryDirectory(prefix=WORK_PREFIX, dir=settings.data_dir)
        self._work = Path(self._scratch.name)
        try:
            self.path = _rebuild(manifest, content, self._work)
        except BaseException:
            self.close()
            raise

    def seal(self) -> None:
        """Make the file single again after it has been written to."""
        database.purge_access(self.path)

    def install(self, reopen: Callable[[], None]) -> None:
        """Replace the live database. The caller holds the exclusive lock."""
        _install(self.path, self._live, self._work, reopen)

    def close(self) -> None:
        self._scratch.cleanup()


def restore_backup(settings: Settings, source: Path, passphrase: str) -> Manifest:
    """Replace the live database. Requires every other process to be stopped.

    Nothing is written before the authentication tag has been verified, and the
    live database is untouched unless every check passes.
    """
    manifest, content = _read_backup(source, passphrase, demo=settings.demo)
    with data_lock(settings.data_dir, exclusive=True), _workdir(settings.data_dir) as work:
        restored = _rebuild(manifest, content, work)
        _install(restored, settings.database_path, work, lambda: None)
    return manifest
