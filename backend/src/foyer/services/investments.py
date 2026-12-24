"""Investments entered by hand: validated writes and the computed portfolio.

The value of an investment is the sum of its holding lines when it has some, else the
one typed by hand; either way it is recorded in dated snapshots. Deletions are soft,
for undo; old ones are purged at startup.
"""

import logging
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Literal, cast
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from foyer.db.models import (
    Investment,
    InvestmentLine,
    InvestmentSnapshot,
    Loan,
    LoanSnapshot,
    Member,
)
from foyer.domain import holdings as line_rules
from foyer.domain import investments as rules
from foyer.domain import member_view as view_rules
from foyer.domain import net_worth
from foyer.domain.budget import share_bp
from foyer.importers.budget_csv import ODD_SPACES
from foyer.services.budget import UNDO_RETENTION, MemberView, check_text, check_undoable
from foyer.services.context import AppContext
from foyer.services.errors import ConflictError, InvalidInputError, NotFoundError

logger = logging.getLogger(__name__)

NAME_MAX = 80
NOTE_MAX = 500
FIRST_DATE = date(2000, 1, 1)
# Days of the history are those of the household, not UTC ones.
TIMEZONE = ZoneInfo("Europe/Paris")
TYPES_WITHOUT_LINES = ("livret", "real_estate")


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
    purchase_price_cents: int | None = None  # properties only


@dataclass(frozen=True)
class SnapshotView:
    date: date
    value_cents: int


@dataclass(frozen=True)
class LineView:
    id: int
    kind: line_rules.LineKind
    name: str
    isin: str | None
    quantity: str | None
    unit_cost: str | None
    last_price: str | None
    price_date: date | None
    price_source: line_rules.PriceSource | None
    cash_cents: int | None
    value_cents: int
    cost_cents: int | None  # securities only, like the gain
    gain_cents: int | None
    gain_bp: int | None  # None without a cost


@dataclass(frozen=True)
class InvestmentView(InvestmentData):
    id: int = 0
    share_bp: int = 0
    history: tuple[SnapshotView, ...] = ()
    wealth_class: net_worth.WealthClass = "other"
    lines: tuple[LineView, ...] = ()  # securities first, cash last
    gain_cents: int | None = None  # over the securities
    gain_bp: int | None = None


@dataclass(frozen=True)
class LoanView:
    id: int
    name: str
    owner_id: int | None
    remaining_cents: int
    monthly_payment_cents: int | None
    note: str
    history: tuple[SnapshotView, ...]


@dataclass(frozen=True)
class WealthHolding:
    kind: Literal["investment", "loan"]
    id: int
    name: str
    owner_id: int | None
    value_cents: int
    share_bp: int | None
    change_cents: int | None
    is_new: bool


@dataclass(frozen=True)
class ClassView:
    wealth_class: net_worth.WealthClass
    value_cents: int
    share_bp: int | None
    change_cents: int | None
    new_count: int
    holdings: list[WealthHolding]


@dataclass(frozen=True)
class MemberWorthView(net_worth.MemberWorth):
    member_id: int


@dataclass(frozen=True)
class WealthView:
    assets_cents: int
    debt_cents: int
    net_cents: int
    debt_share_bp: int | None
    change_cents: int | None
    new_count: int
    comparable_from: str | None
    classes: list[ClassView]
    members: list[MemberWorthView]
    real_estate: net_worth.RealEstate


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
    loans: list[LoanView]
    wealth: WealthView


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
        purchase_price_cents=row.purchase_price_cents,
    )


def live_lines(db: Session, investment_id: int) -> list[InvestmentLine]:
    query = select(InvestmentLine).where(
        InvestmentLine.investment_id == investment_id, InvestmentLine.deleted_at.is_(None)
    )
    # "security" sorts after "cash": descending order puts the cash last.
    return list(db.scalars(query.order_by(InvestmentLine.kind.desc(), InvestmentLine.id)))


def line_amounts(row: InvestmentLine) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
    """Quantity, unit cost and last price; None for one that cannot be read."""
    return (
        line_rules.stored_decimal(row.quantity, line_rules.QUANTITY_PLACES),
        line_rules.stored_decimal(row.unit_cost, line_rules.PRICE_PLACES),
        line_rules.stored_decimal(row.last_price, line_rules.PRICE_PLACES),
    )


def line_is_readable(row: InvestmentLine) -> bool:
    return row.kind == "cash" or None not in line_amounts(row)


def line_value_cents(row: InvestmentLine) -> int:
    """A security whose quantity or price cannot be read counts for 0."""
    if row.kind == "cash":
        return row.cash_cents or 0
    quantity, _, price = line_amounts(row)
    if quantity is None or price is None:
        return 0
    return line_rules.amount_cents(quantity, price)


def _line_view(row: InvestmentLine) -> LineView:
    value = line_value_cents(row)
    cost = gain = None
    quantity, unit_cost, last_price = line_amounts(row)
    if quantity is not None and unit_cost is not None and last_price is not None:
        cost = line_rules.amount_cents(quantity, unit_cost)
        gain = value - cost
    elif row.kind != "cash":
        logger.warning("Holding line %s has an unreadable quantity or price", row.id)
    return LineView(
        id=row.id,
        kind=cast("line_rules.LineKind", row.kind),
        name=row.name,
        isin=row.isin,
        quantity=None if quantity is None else row.quantity,
        unit_cost=None if unit_cost is None else row.unit_cost,
        last_price=None if last_price is None else row.last_price,
        price_date=row.price_date,
        price_source=cast("line_rules.PriceSource | None", row.price_source),
        cash_cents=row.cash_cents,
        value_cents=value,
        cost_cents=cost,
        gain_cents=gain,
        gain_bp=None if gain is None or cost is None else line_rules.gain_bp(gain, cost),
    )


def _half_lines(lines: tuple[LineView, ...], first_up: bool) -> tuple[LineView, ...]:
    """Value, cost and gain of each line at 50/50; what was typed stays as it is."""
    ups = view_rules.round_ups([line.value_cents for line in lines], first_up)
    result = []
    for line, up in zip(lines, ups, strict=True):
        value = view_rules.half(line.value_cents, up)
        cost = None if line.cost_cents is None else view_rules.half(line.cost_cents, up)
        gain = None if cost is None else value - cost
        bp = None if gain is None or cost is None else line_rules.gain_bp(gain, cost)
        result.append(
            replace(line, value_cents=value, cost_cents=cost, gain_cents=gain, gain_bp=bp)
        )
    return tuple(result)


def _investment_view(
    db: Session,
    row: Investment,
    data: InvestmentData,
    *,
    total: int,
    history: list[tuple[date, int]],
    halved_up: bool | None,
) -> InvestmentView:
    """`data` holds the values counted; `halved_up` is set when they are a half."""
    lines = tuple(_line_view(line) for line in live_lines(db, row.id))
    if halved_up is not None:
        lines = _half_lines(lines, halved_up)
    costs = [line.cost_cents for line in lines if line.cost_cents is not None]
    gain = sum(line.gain_cents or 0 for line in lines) if costs else None
    return InvestmentView(
        **asdict(data),
        id=row.id,
        share_bp=share_bp(data.value_cents, total),
        history=tuple(SnapshotView(*point) for point in history),
        wealth_class=net_worth.class_of(data.type),
        lines=lines,
        gain_cents=gain,
        gain_bp=None if gain is None else line_rules.gain_bp(gain, sum(costs)),
    )


def _loans(db: Session) -> list[LoanView]:
    histories: dict[int, list[SnapshotView]] = {}
    for item in db.scalars(select(LoanSnapshot).order_by(LoanSnapshot.on_date)):
        histories.setdefault(item.loan_id, []).append(
            SnapshotView(item.on_date, item.remaining_cents)
        )
    query = select(Loan).where(Loan.deleted_at.is_(None)).order_by(Loan.id)
    return [
        LoanView(
            id=row.id,
            name=row.name,
            owner_id=row.owner_id,
            remaining_cents=row.remaining_cents,
            monthly_payment_cents=row.monthly_payment_cents,
            note=row.note,
            history=tuple(histories.get(row.id, ())),
        )
        for row in db.scalars(query)
    ]


def _member_investments(
    rows: list[Investment],
    items: dict[int, InvestmentData],
    histories: dict[int, list[tuple[date, int]]],
    index: int,
) -> dict[int, bool]:
    """Halve the common investments in place; return the rounding direction of each."""
    common = [row.id for row in rows if row.owner_id is None]
    values = view_rules.round_ups([items[key].value_cents for key in common], index == 0)
    monthly = view_rules.round_ups(
        [items[key].monthly_contribution_cents for key in common], index == 0
    )
    for key, up, monthly_up in zip(common, values, monthly, strict=True):
        item = items[key]
        price = item.purchase_price_cents
        items[key] = replace(
            item,
            value_cents=view_rules.half(item.value_cents, up),
            monthly_contribution_cents=view_rules.half(item.monthly_contribution_cents, monthly_up),
            purchase_price_cents=None if price is None else view_rules.half(price, up),
        )
        # Same direction over time, so that an unchanged value shows no change.
        histories[key] = [(day, view_rules.half(value, up)) for day, value in histories[key]]
    return dict(zip(common, values, strict=True))


def _member_loans(loans: list[LoanView], member_id: int, index: int) -> list[LoanView]:
    """Own loans, plus half of the common ones."""
    own = [loan for loan in loans if loan.owner_id in (None, member_id)]
    ups = iter(
        view_rules.round_ups(
            [loan.remaining_cents for loan in own if loan.owner_id is None], index == 0
        )
    )
    result = []
    for row in own:
        loan = row
        if row.owner_id is None:
            up = next(ups)
            payment = loan.monthly_payment_cents
            loan = replace(
                loan,
                remaining_cents=view_rules.half(loan.remaining_cents, up),
                monthly_payment_cents=None if payment is None else view_rules.half(payment, up),
                history=tuple(
                    SnapshotView(point.date, view_rules.half(point.value_cents, up))
                    for point in loan.history
                ),
            )
        result.append(loan)
    return result


def _wealth(
    ids: list[int],
    index: int | None,
    *,
    rows: list[Investment],
    items: dict[int, InvestmentData],
    histories: dict[int, list[tuple[date, int]]],
    loans: list[LoanView],
    day: date,
) -> WealthView:
    def owner(owner_id: int | None) -> int | None:
        if index is not None:  # the common part is already halved
            return index
        return None if owner_id is None else ids.index(owner_id)

    positions = [
        net_worth.Position(
            row.id,
            net_worth.class_of(items[row.id].type),
            owner(row.owner_id),
            items[row.id].value_cents,
            histories[row.id],
            items[row.id].purchase_price_cents,
        )
        for row in rows
    ]
    positions += [
        net_worth.Position(
            loan.id,
            "loan",
            owner(loan.owner_id),
            loan.remaining_cents,
            [(point.date, point.value_cents) for point in loan.history],
        )
        for loan in loans
    ]
    result = net_worth.summarise(positions, day)
    names = {("investment", row.id): (row.name, row.owner_id) for row in rows}
    names |= {("loan", loan.id): (loan.name, loan.owner_id) for loan in loans}
    classes = []
    for group in result.classes:
        kind: Literal["investment", "loan"] = (
            "loan" if group.wealth_class == "loan" else "investment"
        )
        classes.append(
            ClassView(
                wealth_class=group.wealth_class,
                value_cents=group.value_cents,
                share_bp=group.share_bp,
                change_cents=group.change_cents,
                new_count=group.new_count,
                holdings=[
                    WealthHolding(
                        kind=kind,
                        name=names[kind, item.id][0],
                        owner_id=names[kind, item.id][1],
                        **asdict(item),
                    )
                    for item in group.positions
                ],
            )
        )
    return WealthView(
        assets_cents=result.assets_cents,
        debt_cents=result.debt_cents,
        net_cents=result.net_cents,
        debt_share_bp=result.debt_share_bp,
        change_cents=result.change_cents,
        new_count=result.new_count,
        comparable_from=result.comparable_from,
        real_estate=result.real_estate,
        classes=classes,
        members=[
            MemberWorthView(member_id=member, **asdict(worth))
            for member, worth in zip(ids, result.members, strict=True)
        ],
    )


def _history(db: Session, investment_id: int) -> list[InvestmentSnapshot]:
    query = select(InvestmentSnapshot).where(InvestmentSnapshot.investment_id == investment_id)
    return list(db.scalars(query.order_by(InvestmentSnapshot.on_date)))


def latest_day(db: Session, investment_id: int) -> date:
    """Day of the latest snapshot; every investment has at least one."""
    return _history(db, investment_id)[-1].on_date


def _zones(exposure: rules.Exposure) -> list[ZoneAmounts]:
    return [ZoneAmounts(item.key, item.value_cents, item.share_bp) for item in exposure.by_zone]


def _asset_classes(exposure: rules.Exposure) -> list[AssetClassAmounts]:
    return [
        AssetClassAmounts(item.key, item.value_cents, item.share_bp)
        for item in exposure.by_asset_class
    ]


def _rule_holding(data: InvestmentData, owner: int | None) -> rules.Holding:
    return rules.Holding(
        type=data.type,
        owner=owner,
        value_cents=data.value_cents,
        monthly_contribution_cents=data.monthly_contribution_cents,
        zones=data.zones or {},
        asset_classes=data.asset_classes or {},
    )


def _member_amounts(member: int, value: rules.Amounts, exposure: rules.Exposure) -> MemberAmounts:
    return MemberAmounts(
        member_id=member,
        by_zone=_zones(exposure),
        by_asset_class=_asset_classes(exposure),
        **asdict(value),
    )


def read_portfolio(db: Session, day: date, member_id: int | None = None) -> Portfolio:
    """The household portfolio, or the part of one member: own plus half of the common."""
    members = list(db.scalars(select(Member).order_by(Member.id)))
    ids = [member.id for member in members]
    if member_id is not None and member_id not in ids:
        raise NotFoundError
    index = None if member_id is None else ids.index(member_id)
    query = select(Investment).where(Investment.deleted_at.is_(None)).order_by(Investment.id)
    if member_id is not None:
        query = query.where((Investment.owner_id == member_id) | Investment.owner_id.is_(None))
    rows = list(db.scalars(query))
    items = {row.id: _data(row) for row in rows}
    histories: dict[int, list[tuple[date, int]]] = {row.id: [] for row in rows}
    for item in db.scalars(select(InvestmentSnapshot).order_by(InvestmentSnapshot.on_date)):
        if item.investment_id in histories:
            histories[item.investment_id].append((item.on_date, item.value_cents))
    loans = _loans(db)
    halved: dict[int, bool] = {}
    if member_id is not None and index is not None:
        halved = _member_investments(rows, items, histories, index)
        loans = _member_loans(loans, member_id, index)

    holdings = [
        _rule_holding(items[row.id], None if row.owner_id is None else ids.index(row.owner_id))
        for row in rows
    ]
    result = rules.breakdown(holdings)
    totals = list(zip(ids, result.members, result.member_exposure, strict=True))
    if index is not None:
        # Everything left belongs to the member; breakdown() would halve the common again.
        mine = rules.breakdown([replace(holding, owner=index) for holding in holdings])
        nothing = rules.breakdown([])
        totals = [
            (member, source.members[position], source.member_exposure[position])
            for position, member in enumerate(ids)
            for source in (mine if position == index else nothing,)
        ]
    return Portfolio(
        loans=loans,
        wealth=_wealth(
            ids, index, rows=rows, items=items, histories=histories, loans=loans, day=day
        ),
        members=[MemberView(m.id, m.name, m.color) for m in members],
        investments=[
            _investment_view(
                db,
                row,
                items[row.id],
                total=result.total.value_cents,
                history=histories[row.id],
                halved_up=halved.get(row.id),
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
        member_totals=[_member_amounts(*total) for total in totals],
        by_zone=_zones(result.exposure),
        by_asset_class=_asset_classes(result.exposure),
        evolution=rules.monthly_series(list(histories.values()), day),
    )


def portfolio(ctx: AppContext, member_id: int | None = None) -> Portfolio:
    with ctx.db.begin() as db:
        return read_portfolio(db, today(ctx), member_id)


def get_investment(db: Session, investment_id: int) -> Investment:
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
        property_like = data.type in ("scpi", "real_estate")
        asset_classes = {"real_estate": rules.FULL_BP} if property_like else {}
    return replace(
        data,
        name=name,
        note=note,
        purchase_price_cents=data.purchase_price_cents if data.type == "real_estate" else None,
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
    row.purchase_price_cents = data.purchase_price_cents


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
        return row.id, read_portfolio(db, today(ctx))


def update(
    ctx: AppContext, investment_id: int, changes: dict[str, object]
) -> tuple[int, Portfolio]:
    """Apply a partial change; a new value is recorded in today's snapshot."""
    with ctx.db.begin() as db:
        row = get_investment(db, investment_id)
        previous = row.value_cents
        data = _normalise(db, replace(_data(row), **changes))  # type: ignore[arg-type]
        if live_lines(db, row.id):
            if data.value_cents != previous:
                raise InvalidInputError("La valeur vient des lignes : modifiez-les", "value_cents")
            if data.type in TYPES_WITHOUT_LINES:
                raise InvalidInputError("Ce type ne peut pas avoir de lignes", "type")
        _apply(row, data)
        db.flush()
        if row.value_cents != previous:
            record(db, row.id, today(ctx), row.value_cents)
        return row.id, read_portfolio(db, today(ctx))


def soft_delete(ctx: AppContext, investment_id: int) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = get_investment(db, investment_id)
        row.deleted_at = ctx.clock()
        db.flush()
        return row.id, read_portfolio(db, today(ctx))


def restore(ctx: AppContext, investment_id: int) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = db.get(Investment, investment_id)
        if row is None:
            raise NotFoundError
        if row.deleted_at is not None:
            check_undoable(row.deleted_at, ctx.clock())
            row.deleted_at = None
            db.flush()
        return row.id, read_portfolio(db, today(ctx))


def _check_history_edit(db: Session, row: Investment, day: date) -> None:
    """With lines, only the days before the latest snapshot can be corrected."""
    if live_lines(db, row.id) and day >= _history(db, row.id)[-1].on_date:
        raise ConflictError("La valeur actuelle vient des lignes : modifiez-les")


def _follow_latest(db: Session, row: Investment) -> None:
    if live_lines(db, row.id):
        return
    row.value_cents = _history(db, row.id)[-1].value_cents
    db.flush()


def set_snapshot(
    ctx: AppContext, investment_id: int, day: date, value_cents: int
) -> tuple[int, Portfolio]:
    """Correct, or add, the value of a day that is not in the future."""
    if not FIRST_DATE <= day <= today(ctx):
        raise InvalidInputError("La date doit être comprise entre 2000 et aujourd'hui", "date")
    with ctx.db.begin() as db:
        row = get_investment(db, investment_id)
        _check_history_edit(db, row, day)
        record(db, row.id, day, value_cents)
        _follow_latest(db, row)
        return row.id, read_portfolio(db, today(ctx))


def delete_snapshot(ctx: AppContext, investment_id: int, day: date) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = get_investment(db, investment_id)
        history = _history(db, row.id)
        item = next((item for item in history if item.on_date == day), None)
        if item is None:
            raise NotFoundError
        if len(history) == 1:
            raise ConflictError("Un placement doit garder au moins une valeur dans son historique")
        _check_history_edit(db, row, day)
        db.delete(item)
        db.flush()
        _follow_latest(db, row)
        return row.id, read_portfolio(db, today(ctx))


def startup_purge(ctx: AppContext) -> None:
    """Drop what was deleted too long ago to be undone; snapshots and lines cascade."""
    limit = ctx.clock() - UNDO_RETENTION
    with ctx.db.begin() as db:
        db.execute(delete(Investment).where(Investment.deleted_at <= limit))
        db.execute(delete(InvestmentLine).where(InvestmentLine.deleted_at <= limit))
        db.execute(delete(Loan).where(Loan.deleted_at <= limit))
