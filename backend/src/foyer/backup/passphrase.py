"""Backup passphrase: from a file or an interactive prompt, never from the command line."""

import getpass
from collections.abc import Mapping
from pathlib import Path

from foyer.auth.passwords import common_passwords, normalize
from foyer.backup.errors import BackupError

FILE_VARIABLE = "FOYER_BACKUP_PASSPHRASE_FILE"
MIN_LENGTH = 20
MAX_BYTES = 4096


def check_policy(passphrase: str) -> None:
    """Reject weak passphrases for new backups. Messages never contain the value."""
    if len(passphrase) < MIN_LENGTH:
        raise BackupError(f"passphrase must be at least {MIN_LENGTH} characters", "weak")
    if len(set(passphrase)) == 1 or passphrase.casefold() in common_passwords():
        raise BackupError("passphrase is too common", "common")


def _from_file(path: Path) -> str:
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
        value = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise BackupError("passphrase file is missing or unreadable") from None
    if len(raw) > MAX_BYTES:
        raise BackupError("passphrase file is too large")
    return value.rstrip("\r\n")


def read_passphrase(env: Mapping[str, str], *, new: bool) -> str:
    """Return the normalised passphrase; `new` asks twice and applies the policy."""
    file = env.get(FILE_VARIABLE)
    if file:
        value = _from_file(Path(file))
    else:
        value = getpass.getpass("Backup passphrase: ")
        if new and value != getpass.getpass("Repeat passphrase: "):
            raise BackupError("passphrases do not match")
    value = normalize(value)
    if not value:
        raise BackupError("empty passphrase")
    if new:
        check_policy(value)
    return value
