"""Server-side sessions. Only token hashes are stored."""

from datetime import datetime, timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from foyer.auth.tokens import new_token, token_hash
from foyer.db.models import AuthSession

ABSOLUTE_LIFETIME = timedelta(days=30)
IDLE_TIMEOUT = timedelta(hours=12)
TOUCH_INTERVAL = timedelta(minutes=1)


def create(
    db: Session, member_id: int, device_label: str, now: datetime
) -> tuple[str, AuthSession]:
    """Create a session and return the clear token with its row."""
    token = new_token()
    row = AuthSession(
        token_hash=token_hash(token),
        member_id=member_id,
        device_label=device_label,
        created_at=now,
        last_seen_at=now,
        expires_at=now + ABSOLUTE_LIFETIME,
    )
    db.add(row)
    db.flush()
    return token, row


def resolve(db: Session, token: str, now: datetime) -> AuthSession | None:
    """Return the live session for a token, deleting it if expired or idle."""
    row = db.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash(token)))
    if row is None:
        return None
    if now >= row.expires_at or now - row.last_seen_at >= IDLE_TIMEOUT:
        db.delete(row)
        return None
    if now - row.last_seen_at >= TOUCH_INTERVAL:
        row.last_seen_at = now
    return row


def delete_token(db: Session, token: str) -> None:
    db.execute(delete(AuthSession).where(AuthSession.token_hash == token_hash(token)))


def delete_for_member(db: Session, member_id: int) -> None:
    db.execute(delete(AuthSession).where(AuthSession.member_id == member_id))


def purge_expired(db: Session, now: datetime) -> None:
    db.execute(
        delete(AuthSession).where(
            or_(AuthSession.expires_at <= now, AuthSession.last_seen_at <= now - IDLE_TIMEOUT)
        )
    )
