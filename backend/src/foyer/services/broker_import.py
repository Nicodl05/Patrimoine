"""Import of broker positions into a PEA or a CTO: preview, then all-or-nothing write.

Lines are matched by ISIN. An unchanged line is not touched, so importing the same
file twice changes nothing. Lines absent from the file are only deleted when their
ids are given; cash lines and lines without ISIN are never concerned.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Literal

from sqlalchemy.orm import Session

from foyer.db.models import Investment, InvestmentLine
from foyer.domain import holdings as rules
from foyer.importers import broker_csv
from foyer.services import holdings, investments
from foyer.services.context import AppContext
from foyer.services.errors import ConflictError, InvalidInputError

_HOLDERS = ("pea", "cto")

Status = Literal["new", "changed", "unchanged", "error"]


@dataclass(frozen=True)
class PreviewRow:
    line_number: int
    name: str
    isin: str
    quantity: str | None
    unit_cost: str | None
    last_price: str | None
    value_cents: int | None
    status: Status
    line_id: int | None
    errors: list[str]
    warnings: list[str]


@dataclass(frozen=True)
class AbsentLine:
    line_id: int
    name: str
    isin: str
    quantity: str
    value_cents: int


@dataclass(frozen=True)
class Preview:
    valid: bool
    errors: list[str]
    rows: list[PreviewRow]
    absent: list[AbsentLine]
    price_date: date
    new_count: int
    changed_count: int
    unchanged_count: int
    current_value_cents: int
    # Value after the import if every absent line is deleted.
    new_value_cents: int
    replaces_manual_value: bool


@dataclass(frozen=True)
class Imported:
    created_count: int
    updated_count: int
    unchanged_count: int
    removed_line_ids: list[int]
    portfolio: investments.Portfolio


def _holder(db: Session, investment_id: int) -> Investment:
    row = investments.get_investment(db, investment_id)
    if row.type not in _HOLDERS:
        raise InvalidInputError("Choisissez un PEA ou un CTO", "investment_id")
    return row


def _line_data(row: broker_csv.Row, price_date: date) -> holdings.LineData:
    assert row.quantity is not None  # noqa: S101  # only called on rows without errors
    assert row.unit_cost is not None and row.last_price is not None  # noqa: S101
    return holdings.LineData(
        kind="security",
        name=row.name,
        isin=row.isin,
        quantity=rules.plain(row.quantity),
        unit_cost=rules.plain(row.unit_cost),
        last_price=rules.plain(row.last_price),
        price_date=price_date,
    )


def _newer_price(line: InvestmentLine | None, day: date) -> date | None:
    """Date of the line's price when it is later than the one of the file."""
    if line is None or line.price_date is None or line.price_date <= day:
        return None
    return line.price_date if investments.line_amounts(line)[2] is not None else None


def _write_data(
    row: broker_csv.Row, line: InvestmentLine | None, day: date, overwrite_newer: bool
) -> tuple[holdings.LineData, rules.PriceSource]:
    """What the row writes: a newer price of the line is kept unless asked otherwise."""
    data = _line_data(row, day)
    if line is None or overwrite_newer or _newer_price(line, day) is None:
        return data, "csv"
    source: rules.PriceSource = "csv" if line.price_source == "csv" else "manual"
    return replace(data, last_price=line.last_price, price_date=line.price_date), source


def _preview_row(
    row: broker_csv.Row, lines: dict[str, InvestmentLine], day: date, overwrite_newer: bool
) -> PreviewRow:
    line = lines.get(row.isin)
    data = None
    warnings = list(row.warnings)
    if not row.errors:
        data, _ = _write_data(row, line, day, overwrite_newer)
        newer = _newer_price(line, day)
        if newer is not None:
            outcome = "il sera remplacé" if overwrite_newer else "il est conservé"
            warnings.append(
                f"Le cours enregistré, du {newer:%d/%m/%Y}, est plus récent : {outcome}"
            )
        try:
            holdings.check_amounts(data)
        except InvalidInputError as exc:
            row.errors.append(str(exc))
            data = None
    status: Status
    value = None
    if data is None:
        status = "error"
    else:
        assert data.quantity is not None and data.last_price is not None  # noqa: S101
        value = rules.amount_cents(Decimal(data.quantity), Decimal(data.last_price))
        if line is None:
            status = "new"
        else:
            same = (line.name, line.quantity, line.unit_cost, line.last_price) == (
                data.name,
                data.quantity,
                data.unit_cost,
                data.last_price,
            )
            status = "unchanged" if same else "changed"
    return PreviewRow(
        line_number=row.line_number,
        name=row.name,
        isin=row.isin,
        quantity=None if data is None else data.quantity,
        unit_cost=None if data is None else data.unit_cost,
        last_price=None if data is None else data.last_price,
        value_cents=value,
        status=status,
        line_id=None if line is None else line.id,
        errors=row.errors,
        warnings=warnings,
    )


def _analyse(
    db: Session,
    row: Investment,
    parsed: broker_csv.ParsedFile,
    day: date,
    *,
    overwrite_newer: bool,
    removed_ids: set[int] | None = None,
) -> Preview:
    """`removed_ids` are the lines to delete; None stands for every absent one."""
    current = investments.live_lines(db, row.id)
    by_isin = {line.isin: line for line in current if line.isin is not None}
    rows = [_preview_row(item, by_isin, day, overwrite_newer) for item in parsed.rows]
    in_file = {item.isin for item in parsed.rows}
    absent = [
        AbsentLine(
            line.id,
            line.name,
            isin,
            (investments.line_amounts(line)[0] is not None and line.quantity) or "0",
            investments.line_value_cents(line),
        )
        for isin, line in by_isin.items()
        if isin not in in_file
    ]
    errors = list(parsed.errors)
    removed = {item.line_id for item in absent}
    if removed_ids is not None:
        removed &= removed_ids
    new = sum(item.status == "new" for item in rows)
    if len(current) - len(removed) + new > holdings.MAX_LINES:
        errors.append(f"Un placement est limité à {holdings.MAX_LINES} lignes")
    # Lines that the import neither rewrites nor proposes to delete.
    kept = sum(investments.line_value_cents(line) for line in current if line.isin is None)

    def count(status: Status) -> int:
        return sum(item.status == status for item in rows)

    return Preview(
        valid=not errors and bool(rows) and not count("error"),
        errors=errors,
        rows=rows,
        absent=absent,
        price_date=day,
        new_count=count("new"),
        changed_count=count("changed"),
        unchanged_count=count("unchanged"),
        current_value_cents=row.value_cents,
        new_value_cents=kept + sum(item.value_cents or 0 for item in rows),
        replaces_manual_value=not current,
    )


def _price_date(ctx: AppContext, price_date: date | None) -> date:
    today = investments.today(ctx)
    day = price_date or today
    if not investments.FIRST_DATE <= day <= today:
        raise InvalidInputError(
            "La date doit être comprise entre 2000 et aujourd'hui", "price_date"
        )
    return day


def preview(
    ctx: AppContext,
    investment_id: int,
    content: str,
    price_date: date | None,
    *,
    overwrite_newer_price: bool = False,
) -> Preview:
    """What an import would do; writes nothing."""
    day = _price_date(ctx, price_date)
    parsed = broker_csv.parse(content)
    with ctx.db.begin() as db:
        row = _holder(db, investment_id)
        return _analyse(db, row, parsed, day, overwrite_newer=overwrite_newer_price)


def confirm(
    ctx: AppContext,
    investment_id: int,
    content: str,
    price_date: date | None,
    delete_line_ids: Sequence[int],
    *,
    overwrite_newer_price: bool = False,
) -> Imported:
    """Write every row in one transaction, or nothing if any of them is invalid."""
    day = _price_date(ctx, price_date)
    parsed = broker_csv.parse(content)
    with ctx.db.begin() as db:
        row = _holder(db, investment_id)
        removed = sorted(set(delete_line_ids))
        plan = _analyse(
            db,
            row,
            parsed,
            day,
            overwrite_newer=overwrite_newer_price,
            removed_ids=set(removed),
        )
        if not plan.valid:
            bad = next((item for item in plan.rows if item.errors), None)
            message = (
                plan.errors[0]
                if plan.errors or bad is None
                else f"Ligne {bad.line_number} : {bad.errors[0]}"
            )
            raise InvalidInputError(message, "content")
        if not set(removed) <= {item.line_id for item in plan.absent}:
            raise ConflictError("Les lignes ont changé : relancez l'aperçu")
        lines = {line.id: line for line in investments.live_lines(db, row.id)}
        for parsed_row, item in zip(parsed.rows, plan.rows, strict=True):
            if item.status == "unchanged":
                continue
            if item.line_id is None:
                line = InvestmentLine(investment_id=row.id)
                db.add(line)
            else:
                line = lines[item.line_id]
            existing = None if item.line_id is None else line
            holdings.apply(line, *_write_data(parsed_row, existing, day, overwrite_newer_price))
        for line_id in removed:
            lines[line_id].deleted_at = ctx.clock()
        today = investments.today(ctx)
        holdings.sync_value(db, row, today, dated=day)
        return Imported(
            created_count=plan.new_count,
            updated_count=plan.changed_count,
            unchanged_count=plan.unchanged_count,
            removed_line_ids=removed,
            portfolio=investments.read_portfolio(db, today),
        )
