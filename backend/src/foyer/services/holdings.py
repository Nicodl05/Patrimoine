"""Holding lines of an investment.

While an investment has lines, its value is their sum and every change records the
snapshot of the day. When the last line goes away the value stays as it was and can
be typed by hand again. Deletions are soft, for undo.
"""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from foyer.db.models import Investment, InvestmentLine
from foyer.domain import holdings as rules
from foyer.importers.budget_csv import MAX_CENTS
from foyer.services import investments
from foyer.services.budget import check_text, check_undoable
from foyer.services.context import AppContext
from foyer.services.errors import ConflictError, InvalidInputError, NotFoundError

NAME_MAX = 120
MAX_LINES = 500
_SECURITY_FIELDS = ("isin", "quantity", "unit_cost", "last_price", "price_date")


@dataclass(frozen=True)
class LineData:
    """The editable fields of a line; quantities and prices are decimal texts."""

    kind: rules.LineKind
    name: str
    isin: str | None = None
    quantity: str | None = None
    unit_cost: str | None = None
    last_price: str | None = None
    price_date: date | None = None
    cash_cents: int | None = None


def _canonical(text: str) -> str:
    return rules.plain(Decimal(text.replace(",", ".")))


def check_amounts(data: LineData) -> None:
    """Refuse a security worth, or having cost, more than the largest amount."""
    assert data.quantity and data.unit_cost and data.last_price  # noqa: S101  # checked before
    quantity = Decimal(data.quantity)
    if quantity <= 0:
        raise InvalidInputError("La quantité doit être positive", "quantity")
    if Decimal(data.last_price) <= 0:
        raise InvalidInputError("Le cours doit être positif", "last_price")
    for price, location in ((data.unit_cost, "unit_cost"), (data.last_price, "last_price")):
        if rules.amount_cents(quantity, Decimal(price)) > MAX_CENTS:
            raise InvalidInputError("La valeur de la ligne est trop grande", location)


def _normalise(data: LineData, day: date) -> LineData:
    name = check_text(data.name, NAME_MAX, "Le nom de la ligne", "name")
    if data.kind == "cash":
        for field in _SECURITY_FIELDS:
            if getattr(data, field) is not None:
                raise InvalidInputError("Ce champ ne concerne que les titres", field)
        if data.cash_cents is None:
            raise InvalidInputError("Indiquez le montant des liquidités", "cash_cents")
        return replace(data, name=name)
    if data.cash_cents is not None:
        raise InvalidInputError("Ce champ ne concerne que les liquidités", "cash_cents")
    for field in ("quantity", "unit_cost", "last_price"):
        if getattr(data, field) is None:
            raise InvalidInputError("Ce champ est obligatoire pour un titre", field)
    isin = (data.isin or "").strip().upper() or None
    if isin is not None and not rules.isin_is_valid(isin):
        raise InvalidInputError("Code ISIN invalide", "isin")
    price_date = data.price_date or day
    if not investments.FIRST_DATE <= price_date <= day:
        raise InvalidInputError(
            "La date doit être comprise entre 2000 et aujourd'hui", "price_date"
        )
    assert data.quantity and data.unit_cost and data.last_price  # noqa: S101  # checked above
    result = replace(
        data,
        name=name,
        isin=isin,
        quantity=_canonical(data.quantity),
        unit_cost=_canonical(data.unit_cost),
        last_price=_canonical(data.last_price),
        price_date=price_date,
    )
    check_amounts(result)
    return result


def data_of(row: InvestmentLine) -> LineData:
    """Editable fields; an unreadable quantity or price is left out, to be typed again."""
    quantity, unit_cost, last_price = investments.line_amounts(row)
    return LineData(
        kind="cash" if row.kind == "cash" else "security",
        name=row.name,
        isin=row.isin,
        quantity=None if quantity is None else row.quantity,
        unit_cost=None if unit_cost is None else row.unit_cost,
        last_price=None if last_price is None else row.last_price,
        price_date=row.price_date,
        cash_cents=row.cash_cents,
    )


def apply(row: InvestmentLine, data: LineData, source: rules.PriceSource) -> None:
    row.kind = data.kind
    row.name = data.name
    row.isin = data.isin
    row.quantity = data.quantity
    row.unit_cost = data.unit_cost
    row.last_price = data.last_price
    row.price_date = data.price_date
    row.cash_cents = data.cash_cents
    row.price_source = None if data.kind == "cash" else source


def check_holder(row: Investment) -> None:
    if row.type in investments.TYPES_WITHOUT_LINES:
        raise ConflictError("Ce placement ne peut pas avoir de lignes")


def _check_room(db: Session, investment_id: int, isin: str | None, line_id: int | None) -> None:
    others = [item for item in investments.live_lines(db, investment_id) if item.id != line_id]
    if len(others) >= MAX_LINES:
        raise ConflictError(f"Un placement est limité à {MAX_LINES} lignes")
    if isin is not None and any(item.isin == isin for item in others):
        raise InvalidInputError("Ce code ISIN est déjà dans ce placement", "isin")


def sync_value(db: Session, row: Investment, day: date, dated: date | None = None) -> None:
    """Make the value of a holder follow its lines.

    The snapshot is dated `dated` when that is later than the latest one, else `day`.
    With an unreadable line the last known value is kept rather than a partial sum.
    """
    db.flush()
    lines = investments.live_lines(db, row.id)
    if not lines or not all(map(investments.line_is_readable, lines)):
        return
    value = sum(investments.line_value_cents(item) for item in lines)
    if value != row.value_cents:
        row.value_cents = value
        if dated is not None and dated > investments.latest_day(db, row.id):
            day = dated
        investments.record(db, row.id, day, value)


def add_line(db: Session, row: Investment, data: LineData, day: date) -> InvestmentLine:
    check_holder(row)
    data = _normalise(data, day)
    _check_room(db, row.id, data.isin, None)
    line = InvestmentLine(investment_id=row.id)
    apply(line, data, "manual")
    db.add(line)
    sync_value(db, row, day)
    return line


def create(
    ctx: AppContext, investment_id: int, data: LineData
) -> tuple[int, investments.Portfolio]:
    with ctx.db.begin() as db:
        day = investments.today(ctx)
        line = add_line(db, investments.get_investment(db, investment_id), data, day)
        return line.id, investments.read_portfolio(db, day)


def _line(db: Session, line_id: int) -> tuple[InvestmentLine, Investment]:
    line = db.get(InvestmentLine, line_id)
    if line is None:
        raise NotFoundError
    return line, investments.get_investment(db, line.investment_id)


def update(
    ctx: AppContext, line_id: int, changes: dict[str, object]
) -> tuple[int, investments.Portfolio]:
    """Apply a partial change; a new price is dated today unless a date is given."""
    with ctx.db.begin() as db:
        day = investments.today(ctx)
        line, row = _line(db, line_id)
        if line.deleted_at is not None:
            raise NotFoundError
        before = data_of(line)
        data = _normalise(replace(before, **changes), day)  # type: ignore[arg-type]
        source: rules.PriceSource = "csv" if line.price_source == "csv" else "manual"
        if data.last_price != before.last_price:
            source = "manual"
            if "price_date" not in changes:
                data = replace(data, price_date=day)
        _check_room(db, row.id, data.isin, line.id)
        apply(line, data, source)
        sync_value(db, row, day)
        return line.id, investments.read_portfolio(db, day)


def soft_delete(ctx: AppContext, line_id: int) -> tuple[int, investments.Portfolio]:
    with ctx.db.begin() as db:
        day = investments.today(ctx)
        line, row = _line(db, line_id)
        if line.deleted_at is not None:
            raise NotFoundError
        line.deleted_at = ctx.clock()
        sync_value(db, row, day)
        return line.id, investments.read_portfolio(db, day)


def restore(ctx: AppContext, line_id: int) -> tuple[int, investments.Portfolio]:
    with ctx.db.begin() as db:
        day = investments.today(ctx)
        line, row = _line(db, line_id)
        if line.deleted_at is not None:
            check_undoable(line.deleted_at, ctx.clock())
            check_holder(row)
            _check_room(db, row.id, line.isin, line.id)
            line.deleted_at = None
            sync_value(db, row, day)
        return line.id, investments.read_portfolio(db, day)
