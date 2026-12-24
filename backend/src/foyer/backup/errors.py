"""Backup errors."""

from typing import Literal

Reason = Literal[
    "invalid",
    "format",
    "passphrase",
    "weak",
    "common",
    "newer",
    "mode",
    "too_large",
    "busy",
    "io",
    "unknown",
]


class BackupError(Exception):
    """Raised when a backup cannot be written, read or accepted.

    The message is for the host operator (English); `reason` lets callers word their own.
    """

    def __init__(self, message: str, reason: Reason = "invalid") -> None:
        super().__init__(message)
        self.reason: Reason = reason
