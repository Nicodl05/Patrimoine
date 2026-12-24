"""Persistent progressive throttling.

An attempt is counted before the secret is checked and cleared on success, so that
parallel requests cannot all pass the lock check. No sleeping: callers answer 429.
"""

import hashlib
import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from foyer.db.models import LoginAttempt

THRESHOLD = 5
# Shared by all identifiers: higher, so that one member's typos do not lock the other.
GLOBAL_THRESHOLD = 20
MAX_LOCK_SECONDS = 15 * 60


@dataclass(frozen=True)
class Bucket:
    key_hash: str
    kind: str
    threshold: int = THRESHOLD


def bucket(kind: str, identifier: str, threshold: int = THRESHOLD) -> Bucket:
    """Bucket for an identifier, which is only stored hashed (it is user input)."""
    digest = hashlib.sha256(f"throttle:{kind}:{identifier}".encode()).hexdigest()
    return Bucket(digest, kind, threshold)


def login_buckets(identifier: str) -> list[Bucket]:
    return [bucket("login", identifier), bucket("global", "", GLOBAL_THRESHOLD)]


def lock_seconds(failures: int, threshold: int) -> int:
    if failures < threshold:
        return 0
    return int(min(2 ** min(failures - threshold, 10), MAX_LOCK_SECONDS))


def reserve(db: Session, buckets: list[Bucket], now: datetime) -> int:
    """Count one attempt. Return 0 if allowed, else the seconds to wait (nothing counted)."""
    rows = [db.get(LoginAttempt, (item.key_hash, item.kind)) for item in buckets]
    waits = [
        math.ceil((row.locked_until - now).total_seconds())
        for row in rows
        if row is not None and row.locked_until is not None and row.locked_until > now
    ]
    if waits:
        return max(waits)
    for item, found in zip(buckets, rows, strict=True):
        row = found
        if row is None:
            row = LoginAttempt(key_hash=item.key_hash, kind=item.kind, failures=0, first_at=now)
            db.add(row)
        row.failures += 1
        seconds = lock_seconds(row.failures, item.threshold)
        row.locked_until = now + timedelta(seconds=seconds) if seconds else None
    return 0


def reset(db: Session, buckets: list[Bucket]) -> None:
    for item in buckets:
        db.execute(
            delete(LoginAttempt).where(
                LoginAttempt.key_hash == item.key_hash, LoginAttempt.kind == item.kind
            )
        )
