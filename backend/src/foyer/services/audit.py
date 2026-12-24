"""Audit trail for authentication and member events. Never records secrets."""

from datetime import datetime

from sqlalchemy.orm import Session

from foyer.db.models import AuditLog


def record(
    db: Session, now: datetime, action: str, member_id: int | None, entity: str = "member"
) -> None:
    db.add(AuditLog(member_id=member_id, entity=entity, entity_id=member_id, action=action, at=now))
