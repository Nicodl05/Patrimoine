"""Loans entered by hand: the remaining capital and its dated history."""

from dataclasses import dataclass, replace
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from foyer.db.models import Loan, LoanSnapshot, Member
from foyer.domain.member_view import Share
from foyer.importers.budget_csv import ODD_SPACES
from foyer.services import investments
from foyer.services.budget import check_text, check_undoable
from foyer.services.context import AppContext
from foyer.services.errors import InvalidInputError, NotFoundError


@dataclass(frozen=True)
class LoanData:
    """The editable fields of a loan."""

    name: str
    remaining_cents: int
    owner_id: int | None = None
    monthly_payment_cents: int | None = None
    note: str = ""
    ownership: list[Share] | None = None  # common ones only


def _normalise(db: Session, data: LoanData) -> LoanData:
    name = check_text(data.name, investments.NAME_MAX, "Le nom du crédit", "name")
    note = data.note.translate(ODD_SPACES).strip()
    if len(note) > investments.NOTE_MAX:
        raise InvalidInputError(f"La note est limitée à {investments.NOTE_MAX} caractères", "note")
    if data.owner_id is not None and db.get(Member, data.owner_id) is None:
        raise InvalidInputError("Ce membre n'existe pas", "owner_id")
    investments.check_ownership(db, data.owner_id, data.ownership)
    return replace(data, name=name, note=note)


def _data(row: Loan, ids: list[int]) -> LoanData:
    return LoanData(
        name=row.name,
        remaining_cents=row.remaining_cents,
        owner_id=row.owner_id,
        monthly_payment_cents=row.monthly_payment_cents,
        note=row.note,
        ownership=investments.stored_shares(ids, row.ownership_first_bp),
    )


def _apply(row: Loan, data: LoanData, ids: list[int]) -> None:
    row.name = data.name
    row.remaining_cents = data.remaining_cents
    row.owner_id = data.owner_id
    row.monthly_payment_cents = data.monthly_payment_cents
    row.note = data.note
    row.ownership_first_bp = investments.first_bp_of(ids, data.ownership)


def record(db: Session, loan_id: int, day: date, remaining_cents: int) -> None:
    """One snapshot per day: the last value wins."""
    query = select(LoanSnapshot).where(LoanSnapshot.loan_id == loan_id, LoanSnapshot.on_date == day)
    item = db.scalar(query)
    if item is None:
        db.add(LoanSnapshot(loan_id=loan_id, on_date=day, remaining_cents=remaining_cents))
    else:
        item.remaining_cents = remaining_cents
    db.flush()


def add_loan(db: Session, data: LoanData, day: date) -> Loan:
    row = Loan()
    _apply(row, _normalise(db, data), investments.member_ids(db))
    db.add(row)
    db.flush()
    record(db, row.id, day, row.remaining_cents)
    return row


def create(ctx: AppContext, data: LoanData) -> tuple[int, investments.Portfolio]:
    with ctx.db.begin() as db:
        day = investments.today(ctx)
        row = add_loan(db, data, day)
        return row.id, investments.read_portfolio(db, day)


def _loan(db: Session, loan_id: int) -> Loan:
    row = db.get(Loan, loan_id)
    if row is None or row.deleted_at is not None:
        raise NotFoundError
    return row


def update(
    ctx: AppContext, loan_id: int, changes: dict[str, object]
) -> tuple[int, investments.Portfolio]:
    """Apply a partial change; a new capital is recorded in today's snapshot."""
    with ctx.db.begin() as db:
        day = investments.today(ctx)
        row = _loan(db, loan_id)
        previous = row.remaining_cents
        ids = investments.member_ids(db)
        cleared = investments.with_cleared_ownership(changes)
        merged = replace(_data(row, ids), **cleared)  # type: ignore[arg-type]
        _apply(row, _normalise(db, merged), ids)
        db.flush()
        if row.remaining_cents != previous:
            record(db, row.id, day, row.remaining_cents)
        return row.id, investments.read_portfolio(db, day)


def soft_delete(ctx: AppContext, loan_id: int) -> tuple[int, investments.Portfolio]:
    with ctx.db.begin() as db:
        row = _loan(db, loan_id)
        row.deleted_at = ctx.clock()
        db.flush()
        return row.id, investments.read_portfolio(db, investments.today(ctx))


def restore(ctx: AppContext, loan_id: int) -> tuple[int, investments.Portfolio]:
    with ctx.db.begin() as db:
        row = db.get(Loan, loan_id)
        if row is None:
            raise NotFoundError
        if row.deleted_at is not None:
            check_undoable(row.deleted_at, ctx.clock())
            row.deleted_at = None
            db.flush()
        return row.id, investments.read_portfolio(db, investments.today(ctx))
