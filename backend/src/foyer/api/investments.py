"""Investment routes. Every write answers with the recomputed portfolio."""

from datetime import date

from fastapi import APIRouter, Depends

from foyer.api import investment_schemas as schemas
from foyer.api.deps import Context, require_session
from foyer.api.middleware import MAX_BODY_BYTES
from foyer.services import holdings, investments, loans

router = APIRouter(
    prefix="/api/investments",
    tags=["investments"],
    max_body_size=MAX_BODY_BYTES,
    dependencies=[Depends(require_session)],
)


# Lines and loans are written through their own prefixes; all answer with the portfolio.
lines_router = APIRouter(
    prefix="/api/holding-lines",
    tags=["investments"],
    max_body_size=MAX_BODY_BYTES,
    dependencies=[Depends(require_session)],
)
loans_router = APIRouter(
    prefix="/api/loans",
    tags=["loans"],
    max_body_size=MAX_BODY_BYTES,
    dependencies=[Depends(require_session)],
)


def _change(result: tuple[int, investments.Portfolio]) -> schemas.PortfolioChange:
    changed, portfolio = result
    return schemas.PortfolioChange(
        id=changed, portfolio=schemas.PortfolioOut.model_validate(portfolio)
    )


@router.get("")
def get_portfolio(ctx: Context, member: int | None = None) -> schemas.PortfolioOut:
    return schemas.PortfolioOut.model_validate(investments.portfolio(ctx, member))


@router.post("", status_code=201)
def create_investment(body: schemas.InvestmentCreate, ctx: Context) -> schemas.PortfolioChange:
    fields = investments.with_property(body.model_dump())
    return _change(investments.create(ctx, investments.InvestmentData(**fields)))  # type: ignore[arg-type]


@router.patch("/{investment_id}")
def update_investment(
    investment_id: int, body: schemas.InvestmentUpdate, ctx: Context
) -> schemas.PortfolioChange:
    changes = body.model_dump(exclude_unset=True)
    return _change(investments.update(ctx, investment_id, changes))


@router.post("/{investment_id}/deposits")
def add_deposit(
    investment_id: int, body: schemas.DepositWrite, ctx: Context
) -> schemas.PortfolioChange:
    return _change(investments.deposit(ctx, investment_id, body.amount_cents))


@router.delete("/{investment_id}")
def delete_investment(investment_id: int, ctx: Context) -> schemas.PortfolioChange:
    return _change(investments.soft_delete(ctx, investment_id))


@router.post("/{investment_id}/restore")
def restore_investment(investment_id: int, ctx: Context) -> schemas.PortfolioChange:
    return _change(investments.restore(ctx, investment_id))


@router.put("/{investment_id}/snapshots/{day}")
def set_snapshot(
    investment_id: int, day: date, body: schemas.SnapshotWrite, ctx: Context
) -> schemas.PortfolioChange:
    return _change(investments.set_snapshot(ctx, investment_id, day, body.value_cents))


@router.delete("/{investment_id}/snapshots/{day}")
def delete_snapshot(investment_id: int, day: date, ctx: Context) -> schemas.PortfolioChange:
    return _change(investments.delete_snapshot(ctx, investment_id, day))


@router.post("/{investment_id}/lines", status_code=201)
def create_line(
    investment_id: int, body: schemas.LineCreate, ctx: Context
) -> schemas.PortfolioChange:
    data = holdings.LineData(**body.model_dump())
    return _change(holdings.create(ctx, investment_id, data))


@lines_router.patch("/{line_id}")
def update_line(line_id: int, body: schemas.LineUpdate, ctx: Context) -> schemas.PortfolioChange:
    return _change(holdings.update(ctx, line_id, body.model_dump(exclude_unset=True)))


@lines_router.delete("/{line_id}")
def delete_line(line_id: int, ctx: Context) -> schemas.PortfolioChange:
    return _change(holdings.soft_delete(ctx, line_id))


@lines_router.post("/{line_id}/restore")
def restore_line(line_id: int, ctx: Context) -> schemas.PortfolioChange:
    return _change(holdings.restore(ctx, line_id))


@loans_router.post("", status_code=201)
def create_loan(body: schemas.LoanCreate, ctx: Context) -> schemas.PortfolioChange:
    return _change(loans.create(ctx, loans.LoanData(**body.model_dump())))


@loans_router.patch("/{loan_id}")
def update_loan(loan_id: int, body: schemas.LoanUpdate, ctx: Context) -> schemas.PortfolioChange:
    return _change(loans.update(ctx, loan_id, body.model_dump(exclude_unset=True)))


@loans_router.delete("/{loan_id}")
def delete_loan(loan_id: int, ctx: Context) -> schemas.PortfolioChange:
    return _change(loans.soft_delete(ctx, loan_id))


@loans_router.post("/{loan_id}/restore")
def restore_loan(loan_id: int, ctx: Context) -> schemas.PortfolioChange:
    return _change(loans.restore(ctx, loan_id))
