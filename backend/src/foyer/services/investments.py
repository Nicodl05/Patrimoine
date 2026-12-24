"""Investments entered by hand: validated writes and the computed portfolio.

The value of an investment is always the one of its latest snapshot. Deletions are
soft, for undo; old ones are purged at startup.
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date
from typing import cast
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from foyer.db.models import Investment, InvestmentSnapshot, Member
from foyer.domain import investments as rules
from foyer.domain.budget import share_bp
from foyer.importers.budget_csv import ODD_SPACES
from foyer.services.budget import UNDO_RETENTION, MemberView, check_text, check_undoable
from foyer.services.context import AppContext
from foyer.services.errors import ConflictError, InvalidInputError, NotFoundError

NAME_MAX = 80
NOTE_MAX = 500
FIRST_DATE = date(2000, 1, 1)
# Days of the history are those of the household, not UTC ones.
TIMEZONE = ZoneInfo("Europe/Paris")


@dataclass(frozen=True)
class InvestmentData:
    """The editable fields of an investment."""

    name: str
    type: rules.InvestmentType
    value_cents: int
    owner_id: int | None = None
    monthly_contribution_cents: int = 0
    note: str = ""
    # Basis points per bucket. None stands for the default of the type.
    zones: dict[rules.Zone, int] | None = None
    asset_classes: dict[rules.AssetClass, int] | None = None


@dataclass(frozen=True)
class SnapshotView:
    date: date
    value_cents: int


@dataclass(frozen=True)
class InvestmentView(InvestmentData):
    id: int = 0
    share_bp: int = 0
    history: tuple[SnapshotView, ...] = ()


@dataclass(frozen=True)
class TypeAmounts(rules.Amounts):
    type: rules.InvestmentType


@dataclass(frozen=True)
class OwnerAmounts(rules.Amounts):
    owner_id: int | None


@dataclass(frozen=True)
class ZoneAmounts:
    zone: rules.Zone | rules.Unassigned
    value_cents: int
    share_bp: int


@dataclass(frozen=True)
class AssetClassAmounts:
    asset_class: rules.AssetClass | rules.Unassigned
    value_cents: int
    share_bp: int


@dataclass(frozen=True)
class MemberAmounts(rules.Amounts):
    member_id: int
    by_zone: list[ZoneAmounts]
    by_asset_class: list[AssetClassAmounts]


@dataclass(frozen=True)
class Portfolio:
    members: list[MemberView]
    investments: list[InvestmentView]
    total_value_cents: int
    total_monthly_contribution_cents: int
    by_type: list[TypeAmounts]
    by_owner: list[OwnerAmounts]
    member_totals: list[MemberAmounts]
    by_zone: list[ZoneAmounts]
    by_asset_class: list[AssetClassAmounts]
    evolution: list[rules.MonthTotal]


def today(ctx: AppContext) -> date:
    return ctx.clock().astimezone(TIMEZONE).date()


def _data(row: Investment) -> InvestmentData:
    return InvestmentData(
        name=row.name,
        type=cast("rules.InvestmentType", row.type),
        value_cents=row.value_cents,
        owner_id=row.owner_id,
        monthly_contribution_cents=row.monthly_contribution_cents,
        note=row.note,
        zones=cast("dict[rules.Zone, int]", dict(row.zones)),
        asset_classes=cast("dict[rules.AssetClass, int]", dict(row.asset_classes)),
    )


def _history(db: Session, investment_id: int) -> list[InvestmentSnapshot]:
    query = select(InvestmentSnapshot).where(InvestmentSnapshot.investment_id == investment_id)
    return list(db.scalars(query.order_by(InvestmentSnapshot.on_date)))


def _zones(exposure: rules.Exposure) -> list[ZoneAmounts]:
    return [ZoneAmounts(item.key, item.value_cents, item.share_bp) for item in exposure.by_zone]


def _asset_classes(exposure: rules.Exposure) -> list[AssetClassAmounts]:
    return [
        AssetClassAmounts(item.key, item.value_cents, item.share_bp)
        for item in exposure.by_asset_class
    ]


def _portfolio(db: Session, day: date) -> Portfolio:
    members = list(db.scalars(select(Member).order_by(Member.id)))
    ids = [member.id for member in members]
    query = select(Investment).where(Investment.deleted_at.is_(None)).order_by(Investment.id)
    rows = list(db.scalars(query))
    histories: dict[int, list[tuple[date, int]]] = {row.id: [] for row in rows}
    for item in db.scalars(select(InvestmentSnapshot).order_by(InvestmentSnapshot.on_date)):
        if item.investment_id in histories:
            histories[item.investment_id].append((item.on_date, item.value_cents))
    result = rules.breakdown(
        [
            rules.Holding(
                type=cast("rules.InvestmentType", row.type),
                owner=None if row.owner_id is None else ids.index(row.owner_id),
                value_cents=row.value_cents,
                monthly_contribution_cents=row.monthly_contribution_cents,
                zones=cast("dict[rules.Zone, int]", row.zones),
                asset_classes=cast("dict[rules.AssetClass, int]", row.asset_classes),
            )
            for row in rows
        ]
    )
    return Portfolio(
        members=[MemberView(m.id, m.name, m.color) for m in members],
        investments=[
            InvestmentView(
                **asdict(_data(row)),
                id=row.id,
                share_bp=share_bp(row.value_cents, result.total.value_cents),
                history=tuple(SnapshotView(*point) for point in histories[row.id]),
            )
            for row in rows
        ],
        total_value_cents=result.total.value_cents,
        total_monthly_contribution_cents=result.total.monthly_contribution_cents,
        by_type=[TypeAmounts(type=kind, **asdict(value)) for kind, value in result.by_type],
        by_owner=[
            OwnerAmounts(owner_id=owner, **asdict(value))
            for owner, value in zip((*ids, None), result.by_owner, strict=True)
        ],
        member_totals=[
            MemberAmounts(
                member_id=member,
                by_zone=_zones(exposure),
                by_asset_class=_asset_classes(exposure),
                **asdict(value),
            )
            for member, value, exposure in zip(
                ids, result.members, result.member_exposure, strict=True
            )
        ],
        by_zone=_zones(result.exposure),
        by_asset_class=_asset_classes(result.exposure),
        evolution=rules.monthly_series(list(histories.values()), day),
    )


def portfolio(ctx: AppContext) -> Portfolio:
    with ctx.db.begin() as db:
        return _portfolio(db, today(ctx))


def _investment(db: Session, investment_id: int) -> Investment:
    row = db.get(Investment, investment_id)
    if row is None or row.deleted_at is not None:
        raise NotFoundError
    return row


def _allocation[K: str](values: Mapping[K, int], location: str) -> dict[K, int]:
    """Drop empty buckets and refuse more than 100 %."""
    if any(value < 0 for value in values.values()) or sum(values.values()) > rules.FULL_BP:
        raise InvalidInputError("La répartition ne peut pas dépasser 100 %", location)
    return {key: value for key, value in values.items() if value}


def _normalise(db: Session, data: InvestmentData) -> InvestmentData:
    name = check_text(data.name, NAME_MAX, "Le nom du placement", "name")
    note = data.note.translate(ODD_SPACES).strip()
    if len(note) > NOTE_MAX:
        raise InvalidInputError(f"La note est limitée à {NOTE_MAX} caractères", "note")
    if data.owner_id is not None and db.get(Member, data.owner_id) is None:
        raise InvalidInputError("Ce membre n'existe pas", "owner_id")
    asset_classes = data.asset_classes
    if asset_classes is None:
        asset_classes = {"real_estate": rules.FULL_BP} if data.type == "scpi" else {}
    return replace(
        data,
        name=name,
        note=note,
        zones=_allocation(data.zones or {}, "zones"),
        asset_classes=_allocation(asset_classes, "asset_classes"),
    )


def _apply(row: Investment, data: InvestmentData) -> None:
    row.name = data.name
    row.type = data.type
    row.value_cents = data.value_cents
    row.owner_id = data.owner_id
    row.monthly_contribution_cents = data.monthly_contribution_cents
    row.note = data.note
    row.zones = cast("dict[str, int]", dict(data.zones or {}))
    row.asset_classes = cast("dict[str, int]", dict(data.asset_classes or {}))


def record(db: Session, investment_id: int, day: date, value_cents: int) -> None:
    """One snapshot per day: the last value wins."""
    for item in _history(db, investment_id):
        if item.on_date == day:
            item.value_cents = value_cents
            break
    else:
        db.add(
            InvestmentSnapshot(investment_id=investment_id, on_date=day, value_cents=value_cents)
        )
    db.flush()


def add_investment(db: Session, data: InvestmentData, day: date) -> Investment:
    """Add an investment with the first point of its history, dated `day`."""
    row = Investment()
    _apply(row, _normalise(db, data))
    db.add(row)
    db.flush()
    record(db, row.id, day, row.value_cents)
    return row


def create(ctx: AppContext, data: InvestmentData) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = add_investment(db, data, today(ctx))
        return row.id, _portfolio(db, today(ctx))


def update(
    ctx: AppContext, investment_id: int, changes: dict[str, object]
) -> tuple[int, Portfolio]:
    """Apply a partial change; a new value is recorded in today's snapshot."""
    with ctx.db.begin() as db:
        row = _investment(db, investment_id)
        previous = row.value_cents
        _apply(row, _normalise(db, replace(_data(row), **changes)))  # type: ignore[arg-type]
        db.flush()
        if row.value_cents != previous:
            record(db, row.id, today(ctx), row.value_cents)
        return row.id, _portfolio(db, today(ctx))


def soft_delete(ctx: AppContext, investment_id: int) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = _investment(db, investment_id)
        row.deleted_at = ctx.clock()
        db.flush()
        return row.id, _portfolio(db, today(ctx))


def restore(ctx: AppContext, investment_id: int) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = db.get(Investment, investment_id)
        if row is None:
            raise NotFoundError
        if row.deleted_at is not None:
            check_undoable(row.deleted_at, ctx.clock())
            row.deleted_at = None
            db.flush()
        return row.id, _portfolio(db, today(ctx))


def _follow_latest(db: Session, row: Investment) -> None:
    row.value_cents = _history(db, row.id)[-1].value_cents
    db.flush()


def set_snapshot(
    ctx: AppContext, investment_id: int, day: date, value_cents: int
) -> tuple[int, Portfolio]:
    """Correct, or add, the value of a day that is not in the future."""
    if not FIRST_DATE <= day <= today(ctx):
        raise InvalidInputError("La date doit être comprise entre 2000 et aujourd'hui", "date")
    with ctx.db.begin() as db:
        row = _investment(db, investment_id)
        record(db, row.id, day, value_cents)
        _follow_latest(db, row)
        return row.id, _portfolio(db, today(ctx))


def delete_snapshot(ctx: AppContext, investment_id: int, day: date) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = _investment(db, investment_id)
        history = _history(db, row.id)
        item = next((item for item in history if item.on_date == day), None)
        if item is None:
            raise NotFoundError
        if len(history) == 1:
            raise ConflictError("Un placement doit garder au moins une valeur dans son historique")
        db.delete(item)
        db.flush()
        _follow_latest(db, row)
        return row.id, _portfolio(db, today(ctx))


def startup_purge(ctx: AppContext) -> None:
    """Drop what was deleted too long ago to be undone; snapshots cascade."""
    limit = ctx.clock() - UNDO_RETENTION
    with ctx.db.begin() as db:
        db.execute(delete(Investment).where(Investment.deleted_at <= limit))
