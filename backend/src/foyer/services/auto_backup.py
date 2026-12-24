"""Daily encrypted backup into a host folder. The passphrase is never logged.

Success is read from the files themselves, so it survives a restart and a restore.
"""

import logging
import re
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from sqlalchemy import select

from foyer.backup import container, service
from foyer.backup import passphrase as passphrase_rules
from foyer.backup.errors import BackupError
from foyer.db.lock import LockError
from foyer.db.models import Member
from foyer.services.context import AppContext

Reason = Literal["no_passphrase", "passphrase_too_short", "demo", "folder_not_writable"]

INTERVAL = timedelta(hours=24)
RETENTION_DAYS = 30
MIN_KEPT = 7  # kept whatever their date: a clock set ahead must not wipe the history
CHECK_SECONDS = 3600.0
# A file dated further ahead than this was written with a wrong clock: it is ignored, not deleted.
_CLOCK_SKEW = timedelta(hours=1)
_PREFIX = "foyer-auto-"
_STAMP = "%Y%m%dT%H%M%SZ"
_NAME = re.compile(rf"{_PREFIX}(\d{{8}}T\d{{6}}Z)\.foyerbak")

_BUSY = "Une autre opération utilisait les données : nouvel essai dans une heure"
_IO = "Écriture impossible dans le dossier de sauvegarde (disque plein ou droits insuffisants)"
_FAILED = "La sauvegarde automatique a échoué : consultez les journaux de l'application"

logger = logging.getLogger("foyer.backup")


@dataclass(frozen=True)
class Status:
    """What the interface shows about automatic backups."""

    enabled: bool
    reason: Reason | None
    last_success_at: datetime | None
    last_error: str | None
    retention_days: int = RETENTION_DAYS


def _backups(directory: Path) -> list[tuple[datetime, Path]]:
    """The app's own backups in `directory`, oldest first."""
    found = []
    for path in directory.iterdir():
        match = _NAME.fullmatch(path.name)
        if match is None:
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            with path.open("rb") as handle:
                if handle.read(len(container.MAGIC)) != container.MAGIC:
                    continue
            stamp = datetime.strptime(match[1], _STAMP).replace(tzinfo=UTC)
        except (OSError, ValueError):
            continue
        found.append((stamp, path))
    return sorted(found)


def _dated(directory: Path, now: datetime) -> list[tuple[datetime, Path]]:
    """The backups not dated in the future, oldest first."""
    return [item for item in _backups(directory) if item[0] - now <= _CLOCK_SKEW]


def _latest(directory: Path | None, now: datetime) -> datetime | None:
    if directory is None:
        return None
    try:
        found = _dated(directory, now)
    except OSError:
        return None
    return found[-1][0] if found else None


def _writable(directory: Path) -> bool:
    """Try for real: permission bits do not tell the truth on every bind mount."""
    try:
        with tempfile.NamedTemporaryFile(prefix=".foyer-probe-", dir=directory):
            return True
    except OSError:
        return False


def _prune(directory: Path, now: datetime) -> None:
    """Delete own backups older than the retention, except the `MIN_KEPT` most recent."""
    limit = now - timedelta(days=RETENTION_DAYS)
    try:
        for stamp, path in _dated(directory, now)[:-MIN_KEPT]:
            if stamp < limit:
                path.unlink(missing_ok=True)
    except OSError:
        logger.warning("old automatic backups could not be removed")


class AutoBackup:
    """State of the automatic backups of one running app."""

    def __init__(self, ctx: AppContext) -> None:
        self._ctx = ctx
        self._last_error: str | None = None

    def _prepare(self) -> tuple[str, Path] | Reason:
        """The passphrase and the folder, or why backups are disabled. Read every time."""
        settings = self._ctx.settings
        if settings.demo:
            return "demo"
        file = settings.backup_passphrase_file
        if file is None:
            return "no_passphrase"
        try:
            value = passphrase_rules.read_passphrase(
                {passphrase_rules.FILE_VARIABLE: str(file)}, new=False
            )
        except BackupError:
            return "no_passphrase"
        try:
            passphrase_rules.check_policy(value)
        except BackupError:
            return "passphrase_too_short"
        directory = settings.backup_dir
        if directory is None or not _writable(directory):
            return "folder_not_writable"
        return value, directory

    def status(self) -> Status:
        prepared = self._prepare()
        reason = prepared if isinstance(prepared, str) else None
        # Demo mode does not even read the folder.
        directory = self._ctx.settings.backup_dir
        last = None if reason == "demo" else _latest(directory, self._ctx.clock())
        return Status(
            enabled=reason is None,
            reason=reason,
            last_success_at=last,
            last_error=self._last_error if reason is None else None,
        )

    def _has_household(self) -> bool:
        with self._ctx.db.begin() as db:
            return db.scalar(select(Member.id).limit(1)) is not None

    def _back_up(self) -> bool:
        prepared = self._prepare()
        if isinstance(prepared, str):
            return False
        value, directory = prepared
        now = self._ctx.clock()
        last = _latest(directory, now)
        if last is not None and now - last < INTERVAL:
            self._last_error = None
            return False
        # An empty database (first launch, lost volume) must not become the newest backup.
        if not self._has_household():
            return False
        service.remove_stale_workdirs(directory)
        target = directory / f"{_PREFIX}{now.astimezone(UTC).strftime(_STAMP)}.foyerbak"
        service.export_backup(self._ctx.settings, target, value, self._ctx.clock)
        self._last_error = None
        logger.info("automatic backup written")
        _prune(directory, now)
        return True

    def run_if_due(self) -> bool:
        """Write a backup if the last one is too old. Never raises; True if written."""
        try:
            return self._back_up()
        except (BackupError, LockError) as exc:
            self._last_error = _BUSY if isinstance(exc, LockError) else _FAILED
            logger.error("automatic backup failed: %s", type(exc).__name__)
        except OSError as exc:
            self._last_error = _IO
            logger.error("automatic backup failed: %s", type(exc).__name__)
        except Exception as exc:  # the hourly loop must survive; only the type is logged
            self._last_error = _FAILED
            logger.error("automatic backup failed: %s", type(exc).__name__)
        return False
