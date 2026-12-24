"""Household members: first-launch creation, profile and passwords."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from foyer.auth import passwords, sessions, throttle
from foyer.auth.names import name_key
from foyer.clock import Clock, utc_now
from foyer.db.engine import SessionMaker
from foyer.db.models import Member
from foyer.services import audit, defaults
from foyer.services.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    ThrottledError,
    WrongPasswordError,
)

HOUSEHOLD_SIZE = 2
NAME_MAX_LENGTH = 50
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")

_SETUP_CLOSED = "Le premier lancement est déjà effectué"
_NAME_TAKEN = "Les deux membres doivent avoir des prénoms différents"


@dataclass(frozen=True)
class NewMember:
    name: str
    color: str
    password: str = field(repr=False)


def _check_name(name: str, location: str) -> str:
    display = name.strip()
    if not name_key(display) or len(display) > NAME_MAX_LENGTH or not display.isprintable():
        raise InvalidInputError(
            f"Le prénom doit contenir de 1 à {NAME_MAX_LENGTH} caractères", location
        )
    return display


def _check_color(color: str, location: str) -> str:
    if not _COLOR.fullmatch(color):
        raise InvalidInputError("La couleur doit être au format #RRGGBB", location)
    return color.lower()


def _new_hash(password: str, member_name: str, location: str, *, allow_public: bool = False) -> str:
    try:
        value = passwords.check_policy(password, member_name, allow_public=allow_public)
    except passwords.PasswordPolicyError as exc:
        raise InvalidInputError(str(exc), location) from None
    return passwords.hash_password(value)


def _count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Member)) or 0


def list_members(maker: SessionMaker) -> list[Member]:
    with maker.begin() as db:
        return list(db.scalars(select(Member).order_by(Member.id)))


def setup_required(maker: SessionMaker) -> bool:
    """True while no member exists."""
    with maker.begin() as db:
        return not _count(db)


def create_household(
    maker: SessionMaker,
    new: Sequence[NewMember],
    clock: Clock = utc_now,
    on_created: Callable[[Session, Sequence[Member]], None] | None = None,
    *,
    allow_public_passwords: bool = False,
) -> list[Member]:
    """Create both members at once; only possible while there is none.

    `on_created` runs in the same transaction.
    """
    if not setup_required(maker):
        raise ConflictError(_SETUP_CLOSED)
    if len(new) != HOUSEHOLD_SIZE:
        raise InvalidInputError("Le foyer compte exactement deux membres", "members")
    names = [_check_name(item.name, f"members.{i}.name") for i, item in enumerate(new)]
    if len({name_key(name) for name in names}) != HOUSEHOLD_SIZE:
        raise InvalidInputError(_NAME_TAKEN, "members.1.name")
    colors = [_check_color(item.color, f"members.{i}.color") for i, item in enumerate(new)]
    hashes = [
        _new_hash(
            item.password,
            names[i],
            f"members.{i}.password",
            allow_public=allow_public_passwords,
        )
        for i, item in enumerate(new)
    ]
    now = clock()
    # Transactions start with BEGIN IMMEDIATE: this count cannot be outdated at commit.
    with maker.begin() as db:
        if _count(db):
            raise ConflictError(_SETUP_CLOSED)
        created = [
            Member(
                created_at=now,
                updated_at=now,
                name=name,
                name_key=name_key(name),
                color=color,
                password_hash=password_hash,
            )
            for name, color, password_hash in zip(names, colors, hashes, strict=True)
        ]
        db.add_all(created)
        db.flush()
        for member in created:
            audit.record(db, now, "member.created", member.id)
        if on_created:
            on_created(db, created)
        return created


def update_member(
    maker: SessionMaker,
    member_id: int,
    *,
    actor_id: int,
    name: str | None,
    color: str | None,
    clock: Clock = utc_now,
) -> Member:
    """Change the first name and/or colour of a member."""
    display = None if name is None else _check_name(name, "name")
    shade = None if color is None else _check_color(color, "color")
    now = clock()
    with maker.begin() as db:
        member = db.get(Member, member_id)
        if member is None:
            raise NotFoundError
        changed = False
        if display is not None and display != member.name:
            key = name_key(display)
            other = select(Member.id).where(Member.name_key == key, Member.id != member_id)
            if db.scalar(other) is not None:
                raise ConflictError(_NAME_TAKEN)
            defaults.rename_default_lines(db, member.id, member.name, display)
            member.name, member.name_key, changed = display, key, True
        if shade is not None and shade != member.color:
            member.color, changed = shade, True
        if changed:
            member.updated_at = now
            member.updated_by = actor_id
            member.version += 1
            audit.record(db, now, "member.updated", member.id)
        return member


def change_password(
    maker: SessionMaker,
    member_id: int,
    *,
    current: str,
    new: str,
    label: str,
    clock: Clock = utc_now,
) -> str:
    """Change one's own password; revoke every session and return a new session token."""
    buckets = [throttle.bucket("reauth", str(member_id))]
    with maker.begin() as db:
        wait = throttle.reserve(db, buckets, clock())
        member = db.get_one(Member, member_id)
        stored, name = member.password_hash, member.name
    if wait:
        raise ThrottledError(wait)
    if not passwords.verify_password(stored, current):
        raise WrongPasswordError
    with maker.begin() as db:
        throttle.reset(db, buckets)
    password_hash = _new_hash(new, name, "new_password")
    now = clock()
    with maker.begin() as db:
        member = db.get_one(Member, member_id)
        if member.password_hash != stored:
            raise WrongPasswordError  # changed while verifying
        member.password_hash = password_hash
        member.updated_at = now
        member.updated_by = member_id
        member.version += 1
        sessions.delete_for_member(db, member_id)
        audit.record(db, now, "member.password_changed", member_id)
        return sessions.create(db, member_id, label, now)[0]


def reset_password(maker: SessionMaker, name: str, password: str, clock: Clock = utc_now) -> None:
    """Set a forgotten password (host command): revoke sessions and lift login locks."""
    key = name_key(name)
    by_name = select(Member).where(Member.name_key == key)
    with maker.begin() as db:
        member = db.scalar(by_name)
        if member is None:
            raise NotFoundError("Aucun membre ne porte ce prénom")
        display = member.name
    password_hash = _new_hash(password, display, "password")
    now = clock()
    with maker.begin() as db:
        member = db.scalars(by_name).one()
        member.password_hash = password_hash
        member.updated_at = now
        member.version += 1
        sessions.delete_for_member(db, member.id)
        throttle.reset(
            db, [*throttle.login_buckets(key), throttle.bucket("reauth", str(member.id))]
        )
        audit.record(db, now, "member.password_reset", member.id)
