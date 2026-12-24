"""Backup download and in-process restore. Secrets and file contents are never logged.

The account password and the backup passphrase are throttled separately, per member.
"""

import base64
import binascii
import logging
import sqlite3
from datetime import timedelta

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from foyer.auth import passwords, throttle
from foyer.backup import passphrase as passphrase_rules
from foyer.backup import service
from foyer.backup.errors import BackupError
from foyer.db import engine, migrate
from foyer.db.lock import DataLock, LockError
from foyer.db.models import LoginAttempt, Member
from foyer.services import audit
from foyer.services.context import AppContext
from foyer.services.errors import ThrottledError, WrongPasswordError

logger = logging.getLogger("foyer.backup")

# What fits, once in base64, in the body limit of the restore route.
MAX_UPLOAD_BYTES = 23 * 1024 * 1024
# The export counter starts over after this long.
EXPORT_WINDOW = timedelta(hours=1)


def _record(ctx: AppContext, action: str, member_id: int) -> None:
    with ctx.db.begin() as db:
        audit.record(db, ctx.clock(), action, member_id, entity="backup")


def _normalize(passphrase: str) -> str:
    value = passwords.normalize(passphrase)
    try:
        value.encode()
    except UnicodeEncodeError:
        raise BackupError("the passphrase is not valid text", "passphrase") from None
    return value


def _throttle_export(ctx: AppContext, member_id: int) -> None:
    """Every export counts: it is costly and it takes all the data out."""
    item = throttle.bucket("export", str(member_id))
    now = ctx.clock()
    with ctx.db.begin() as db:
        row = db.get(LoginAttempt, (item.key_hash, item.kind))
        if row is not None and row.first_at <= now - EXPORT_WINDOW:
            db.delete(row)
            db.flush()
        wait = throttle.reserve(db, [item], now)
    if wait:
        raise ThrottledError(wait)


def export(ctx: AppContext, member_id: int, *, password: str, passphrase: str) -> bytes:
    """Encrypted backup of the live database, refused if it could not be restored."""
    _check_password(ctx, member_id, password)
    value = _normalize(passphrase)
    passphrase_rules.check_policy(value)
    _throttle_export(ctx, member_id)
    _, blob = service.create_backup(ctx.settings, value, ctx.clock)
    if len(blob) > MAX_UPLOAD_BYTES:
        raise BackupError("the backup is too large", "too_large")
    _record(ctx, "backup.exported", member_id)
    return blob


def _reserve(ctx: AppContext, buckets: list[throttle.Bucket]) -> None:
    with ctx.db.begin() as db:
        wait = throttle.reserve(db, buckets, ctx.clock())
    if wait:
        raise ThrottledError(wait)


def _reset(ctx: AppContext, buckets: list[throttle.Bucket]) -> None:
    with ctx.db.begin() as db:
        throttle.reset(db, buckets)


def _check_password(ctx: AppContext, member_id: int, password: str) -> None:
    # Same bucket as the password change: one budget of guesses for the account password.
    buckets = [throttle.bucket("reauth", str(member_id))]
    _reserve(ctx, buckets)
    with ctx.db.begin() as db:
        stored = db.get_one(Member, member_id).password_hash
    if not passwords.verify_password(stored, password):
        _record(ctx, "backup.password_refused", member_id)
        raise WrongPasswordError
    _reset(ctx, buckets)


def _decode(content_base64: str) -> bytes:
    try:
        blob = base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError):
        raise BackupError("the content is not base64", "format") from None
    if len(blob) > MAX_UPLOAD_BYTES:
        raise BackupError("the backup is too large", "too_large")
    return blob


def stage_restore(
    ctx: AppContext, member_id: int, *, password: str, passphrase: str, content_base64: str
) -> service.StagedRestore:
    """Run every check and prepare the new database aside; the live data is not replaced.

    The caller must `close()` the result.
    """
    _check_password(ctx, member_id, password)
    blob = _decode(content_base64)
    buckets = [throttle.bucket("backup", str(member_id))]
    _reserve(ctx, buckets)
    try:
        manifest, content = service.open_backup(
            blob, _normalize(passphrase), demo=ctx.settings.demo
        )
        _reset(ctx, buckets)
        staged = service.StagedRestore(ctx.settings, manifest, content)
    except BackupError:
        _record(ctx, "backup.restore_refused", member_id)
        raise
    return staged


def apply_restore(
    ctx: AppContext,
    staged: service.StagedRestore,
    member_id: int,
    *,
    db_engine: Engine,
    lock: DataLock,
) -> None:
    """Swap the staged database in. No other request may be running.

    On failure the previous database is still, or again, the live one, unless the error
    has reason "unknown".
    """

    def reopen() -> None:
        try:
            migrate.upgrade(db_engine)
        finally:
            db_engine.dispose()  # no connection may outlive a rollback

    try:
        _write_restore_audit(ctx, staged, member_id)
        with lock.exclusive():
            db_engine.dispose()
            staged.install(reopen)
    except BackupError as exc:
        if exc.reason == "unknown":
            logger.critical("restore failed and the state of the database is not known")
        raise
    except LockError:
        raise BackupError("another command is using the data", "busy") from None
    except (OSError, sqlite3.Error, SQLAlchemyError) as exc:
        logger.error("restore failed: %s", type(exc).__name__)
        raise BackupError("the restore failed", "io") from None
    logger.info("database restored from a backup")


def _write_restore_audit(ctx: AppContext, staged: service.StagedRestore, member_id: int) -> None:
    """Written in the new database, so that it arrives with the swap."""
    db_engine = engine.make_engine(staged.path)
    try:
        with engine.make_sessionmaker(db_engine).begin() as db:
            audit.record(db, ctx.clock(), "backup.restored", member_id, entity="backup")
    finally:
        db_engine.dispose()
    staged.seal()
