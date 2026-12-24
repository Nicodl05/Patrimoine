"""Login, sessions and logout.

Errors that must persist a counter are raised after the transaction has committed.
"""

from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import delete, or_, select

from foyer.auth import passwords, sessions, throttle
from foyer.auth.names import name_key
from foyer.db.models import AuthSession, LoginAttempt, Member
from foyer.services import audit
from foyer.services.context import AppContext
from foyer.services.errors import InvalidCredentialsError, NotFoundError, ThrottledError

ATTEMPT_RETENTION = timedelta(hours=24)


@dataclass(frozen=True)
class Principal:
    """The authenticated caller."""

    session_id: int
    member_id: int
    member_name: str
    member_color: str
    token: str = field(repr=False)


def startup_purge(ctx: AppContext) -> None:
    now = ctx.clock()
    with ctx.db.begin() as db:
        sessions.purge_expired(db, now)
        db.execute(
            delete(LoginAttempt).where(
                LoginAttempt.first_at <= now - ATTEMPT_RETENTION,
                or_(LoginAttempt.locked_until.is_(None), LoginAttempt.locked_until <= now),
            )
        )


def refuse_demo_passwords(ctx: AppContext) -> None:
    """Stop a real start while a member still uses a published demo password."""
    with ctx.db.begin() as db:
        hashes = list(db.scalars(select(Member.password_hash)))
    for stored in hashes:
        if any(passwords.verify_password(stored, p) for p in passwords.PUBLIC_DEMO_PASSWORDS):
            raise RuntimeError(
                "Démarrage refusé : un membre utilise un mot de passe public de démonstration. "
                "Changez-le avec la commande « foyer reset-password <prénom> »."
            )


def authenticate(ctx: AppContext, token: str) -> Principal | None:
    now = ctx.clock()
    with ctx.db.begin() as db:
        row = sessions.resolve(db, token, now)
        if row is None:
            return None
        member = db.get(Member, row.member_id)
        if member is None or not member.is_active:
            db.delete(row)
            return None
        return Principal(
            session_id=row.id,
            member_id=member.id,
            member_name=member.name,
            member_color=member.color,
            token=token,
        )


def login(
    ctx: AppContext, name: str, password: str, *, label: str, previous_token: str | None
) -> Principal:
    """Check the password and open a new session.

    The global counter never locks out a member who knows the password and whose own
    counter is under threshold; every wrong attempt gets the same answer, known or not.
    """
    identifier = name_key(name)
    own, shared = throttle.login_buckets(identifier)
    now = ctx.clock()
    global_wait = 0
    with ctx.db.begin() as db:
        found = db.execute(
            select(Member.id, Member.password_hash).where(
                Member.name_key == identifier, Member.is_active
            )
        ).first()
        member_id = found.id if found else None
        wait = throttle.reserve(db, [own], now)
        if wait:
            audit.record(db, now, "auth.login_throttled", member_id)
        else:
            global_wait = throttle.reserve(db, [shared], now)
    if wait:
        raise ThrottledError(wait)

    stored = found.password_hash if found else None
    valid = passwords.verify_password(stored, password)
    if not (found and valid):
        action = "auth.login_throttled" if global_wait else "auth.login_failed"
        with ctx.db.begin() as db:
            audit.record(db, ctx.clock(), action, member_id)
        if global_wait:
            raise ThrottledError(global_wait)
        raise InvalidCredentialsError
    new_hash = (
        passwords.hash_password(password) if passwords.needs_rehash(found.password_hash) else None
    )

    now = ctx.clock()
    with ctx.db.begin() as db:
        member = db.get(Member, found.id)
        if member is None or member.password_hash != found.password_hash:
            raise InvalidCredentialsError  # changed while verifying
        if new_hash:
            member.password_hash = new_hash
        throttle.reset(db, [own, shared])
        if previous_token:
            sessions.delete_token(db, previous_token)
        token, row = sessions.create(db, member.id, label, now)
        audit.record(db, now, "auth.login", member.id)
        return Principal(row.id, member.id, member.name, member.color, token)


def logout(ctx: AppContext, principal: Principal) -> None:
    with ctx.db.begin() as db:
        sessions.delete_token(db, principal.token)
        audit.record(db, ctx.clock(), "auth.logout", principal.member_id)


def list_sessions(ctx: AppContext, member_id: int) -> list[AuthSession]:
    now = ctx.clock()
    with ctx.db.begin() as db:
        sessions.purge_expired(db, now)
        return list(
            db.scalars(
                select(AuthSession)
                .where(AuthSession.member_id == member_id)
                .order_by(AuthSession.id)
            )
        )


def revoke_session(ctx: AppContext, member_id: int, session_id: int) -> None:
    with ctx.db.begin() as db:
        row = db.get(AuthSession, session_id)
        if row is None or row.member_id != member_id:
            raise NotFoundError
        db.delete(row)
        audit.record(db, ctx.clock(), "auth.session_revoked", member_id)
