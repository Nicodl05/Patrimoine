"""Loans: what was borrowed, the remaining capital and its dated history.

The remaining capital is typed by hand, or computed from the terms of the loan
(`balance_mode` "auto"). An automatic loan records no snapshot: its history is
computed on read from `auto_since`. See ADR 0011.
"""

from dataclasses import dataclass, replace
from datetime import date
from typing import cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from foyer.db.models import Loan, LoanSnapshot, Member
from foyer.domain import amortization
from foyer.domain import loans as rules
from foyer.domain.member_view import Share
from foyer.importers.budget_csv import MAX_CENTS, ODD_SPACES
from foyer.services import investments
from foyer.services.budget import check_text, check_undoable, spending_lines
from foyer.services.context import AppContext
from foyer.services.errors import InvalidInputError, NotFoundError


@dataclass(frozen=True)
class LoanData:
    """The editable fields of a loan."""

    name: str
    remaining_cents: int | None = None  # required unless the balance is automatic
    owner_id: int | None = None
    monthly_payment_cents: int | None = None
    note: str = ""
    ownership: list[Share] | None = None  # common ones only
    lender: str | None = None
    principal_cents: int | None = None
    rate_bp: int | None = None
    start_date: date | None = None  # first instalment
    duration_months: int | None = None
    borrower_insurer: str | None = None
    borrower_insurance_cents: int | None = None  # monthly
    balance_mode: rules.BalanceMode | None = None  # None stands for manual
    repayment_line_id: int | None = None  # None lets the line be found automatically


_TERMS = ("principal_cents", "rate_bp", "start_date", "duration_months")


def _computed(data: LoanData, day: date) -> amortization.Computed | None:
    if (
        data.principal_cents is None
        or data.rate_bp is None
        or data.start_date is None
        or data.duration_months is None
    ):
        return None
    terms = amortization.Terms(
        data.principal_cents, data.rate_bp, data.start_date, data.duration_months
    )
    return amortization.compute(terms, day)


def _balance(data: LoanData, day: date) -> LoanData:
    """Fill the remaining capital and instalment of an automatic loan."""
    if data.balance_mode != "auto":
        if data.remaining_cents is None:
            raise InvalidInputError("Indiquez le capital restant dû", "remaining_cents")
        return replace(data, balance_mode="manual")
    computed = _computed(data, day)
    if computed is None:
        missing = next(name for name in _TERMS if getattr(data, name) is None)
        raise InvalidInputError(
            "Pour le calcul automatique, indiquez le montant emprunté, le taux, "
            "la date de première échéance et la durée",
            missing,
        )
    if computed.monthly_payment_cents > MAX_CENTS:
        raise InvalidInputError("La mensualité calculée est trop grande", "principal_cents")
    return replace(
        data,
        remaining_cents=computed.remaining_cents,
        monthly_payment_cents=computed.monthly_payment_cents,
    )


def _normalise(db: Session, data: LoanData, day: date) -> LoanData:
    name = check_text(data.name, investments.NAME_MAX, "Le nom du crédit", "name")
    note = data.note.translate(ODD_SPACES).strip()
    if len(note) > investments.NOTE_MAX:
        raise InvalidInputError(f"La note est limitée à {investments.NOTE_MAX} caractères", "note")
    if data.owner_id is not None and db.get(Member, data.owner_id) is None:
        raise InvalidInputError("Ce membre n'existe pas", "owner_id")
    investments.check_ownership(db, data.owner_id, data.ownership)
    if data.start_date is not None and not rules.FIRST_DAY <= data.start_date <= rules.LAST_DAY:
        raise InvalidInputError("La date doit être comprise entre 1900 et 2100", "start_date")
    data = replace(
        data,
        name=name,
        note=note,
        lender=investments.optional_text(data.lender, "Le prêteur", "lender"),
        borrower_insurer=investments.optional_text(
            data.borrower_insurer, "L'assureur", "borrower_insurer"
        ),
    )
    return _balance(data, day)


def _data(row: Loan, ids: list[int]) -> LoanData:
    return LoanData(
        name=row.name,
        remaining_cents=row.remaining_cents,
        owner_id=row.owner_id,
        monthly_payment_cents=row.monthly_payment_cents,
        note=row.note,
        ownership=investments.stored_shares(ids, row.ownership_first_bp),
        lender=row.lender,
        principal_cents=row.principal_cents,
        rate_bp=row.rate_bp,
        start_date=row.start_date,
        duration_months=row.duration_months,
        borrower_insurer=row.borrower_insurer,
        borrower_insurance_cents=row.borrower_insurance_cents,
        balance_mode=cast("rules.BalanceMode", row.balance_mode),
        repayment_line_id=row.repayment_line_id,
    )


def _apply(row: Loan, data: LoanData, ids: list[int], day: date) -> None:
    assert data.remaining_cents is not None and data.balance_mode  # noqa: S101  # normalised
    if data.balance_mode == "manual":
        row.auto_since = None
    elif row.auto_since is None:
        row.auto_since = day
    row.balance_mode = data.balance_mode
    row.lender = data.lender
    row.principal_cents = data.principal_cents
    row.rate_bp = data.rate_bp
    row.start_date = data.start_date
    row.duration_months = data.duration_months
    row.borrower_insurer = data.borrower_insurer
    row.borrower_insurance_cents = data.borrower_insurance_cents
    row.repayment_line_id = data.repayment_line_id
    row.name = data.name
    row.remaining_cents = data.remaining_cents
    row.owner_id = data.owner_id
    row.monthly_payment_cents = data.monthly_payment_cents
    row.note = data.note
    row.ownership_first_bp = investments.first_bp_of(ids, data.ownership)


def _check_repayment_line(db: Session, line_id: int | None) -> None:
    if line_id is None:
        return
    if all(line.rule.id != line_id for line in spending_lines(db)[1]):
        raise InvalidInputError(
            "Choisissez une ligne de dépense existante du budget", "repayment_line_id"
        )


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
    _check_repayment_line(db, data.repayment_line_id)
    row = Loan()
    _apply(row, _normalise(db, data, day), investments.member_ids(db), day)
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


def _leave_auto(db: Session, row: Loan, day: date) -> None:
    """Keep the computed history, and today's capital, as ordinary snapshots."""
    terms = investments.loan_terms(row)
    if terms is None:
        return
    since = row.auto_since or day
    points = amortization.history(terms, since, day)
    for on_date, remaining in points:
        record(db, row.id, on_date, remaining)
    row.remaining_cents = points[-1][1]
    row.monthly_payment_cents = amortization.monthly_payment_cents(terms)
    record(db, row.id, day, row.remaining_cents)


def update(
    ctx: AppContext, loan_id: int, changes: dict[str, object]
) -> tuple[int, investments.Portfolio]:
    """Apply a partial change; a new manual capital is recorded in today's snapshot."""
    with ctx.db.begin() as db:
        day = investments.today(ctx)
        row = _loan(db, loan_id)
        # A null capital or mode keeps the current one.
        changes = {
            key: value
            for key, value in changes.items()
            if value is not None or key not in ("remaining_cents", "balance_mode")
        }
        if row.balance_mode == "auto" and changes.get("balance_mode") == "manual":
            # What was computed becomes the base that the changes apply to.
            _leave_auto(db, row, day)
        previous = row.remaining_cents
        chosen = changes.get("repayment_line_id")
        # A choice sent back unchanged is kept, even if its line was deleted since.
        if chosen != row.repayment_line_id:
            _check_repayment_line(db, cast("int | None", chosen))
        ids = investments.member_ids(db)
        cleared = investments.with_cleared_ownership(changes)
        merged = replace(_data(row, ids), **cleared)  # type: ignore[arg-type]
        _apply(row, _normalise(db, merged, day), ids, day)
        db.flush()
        if row.balance_mode == "manual" and row.remaining_cents != previous:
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
