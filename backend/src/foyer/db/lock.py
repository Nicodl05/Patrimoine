"""Advisory lock on the data directory.

Every process using the live database (app, CLI commands) holds it shared; restore
needs it exclusively, hence only runs while everything else is stopped. The kernel
releases it when the process dies, so there is no stale lock to clean up.
"""

import fcntl
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

LOCK_NAME = "app.lock"


class LockError(Exception):
    """Raised when the data directory is used in an incompatible way."""


@contextmanager
def data_lock(data_dir: Path, *, exclusive: bool = False) -> Iterator[None]:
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
        yield
    finally:
        os.close(fd)
