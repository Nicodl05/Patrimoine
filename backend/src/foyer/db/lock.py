"""Advisory lock on the data directory.

Every process using the live database (app, CLI commands) holds it shared; restore
needs it exclusively, hence only runs while everything else is stopped. The kernel
releases it when the process dies, so there is no stale lock to clean up.
The running app upgrades its own lock to restore in process.
"""

import fcntl
import logging
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

LOCK_NAME = "app.lock"
_RETRIES = 50
_RETRY_SECONDS = 0.1

logger = logging.getLogger("foyer.lock")


class LockError(Exception):
    """Raised when the data directory is used in an incompatible way."""


class DataLock:
    """A held lock, which the running app can turn exclusive for a restore."""

    def __init__(self, fd: int) -> None:
        self._fd = fd

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        """Upgrade a shared lock without waiting, then go back to shared.

        Raises:
            LockError: another process uses the data directory.
        """
        try:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise LockError("Une autre commande utilise les données") from None
            yield
        finally:
            # A failed conversion may have dropped the shared lock too.
            self._share_again()

    def _share_again(self) -> None:
        """Never block: waiting here would freeze the app. Without the lock, stop."""
        for _ in range(_RETRIES):
            try:
                fcntl.flock(self._fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
                return
            except BlockingIOError:
                time.sleep(_RETRY_SECONDS)
        logger.critical("the shared data lock could not be taken back: stopping")
        os._exit(1)


@contextmanager
def data_lock(data_dir: Path, *, exclusive: bool = False) -> Iterator[DataLock]:
    """Hold the lock without waiting.

    Raises:
        LockError: a conflicting holder exists.
    """
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(data_dir / LOCK_NAME, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        operation = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        try:
            fcntl.flock(fd, operation | fcntl.LOCK_NB)
        except BlockingIOError:
            raise LockError(
                "L'application est en cours d'exécution : arrêtez-la d'abord"
                if exclusive
                else "Une restauration est en cours : réessayez plus tard"
            ) from None
        yield DataLock(fd)
    finally:
        os.close(fd)
