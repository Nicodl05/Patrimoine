"""Investment routes. Every write answers with the recomputed portfolio."""

from datetime import date

from fastapi import APIRouter, Depends

from foyer.api import investment_schemas as schemas
from foyer.api.deps import Context, require_session
from foyer.api.middleware import MAX_BODY_BYTES
from foyer.services import investments

router = APIRouter(
    prefix="/api/investments",
    tags=["investments"],
    max_body_size=MAX_BODY_BYTES,
    dependencies=[Depends(require_session)],
)


def _change(result: tuple[int, investments.Portfolio]) -> schemas.PortfolioChange:
    changed, portfolio = result
    return schemas.PortfolioChange(
        id=changed, portfolio=schemas.PortfolioOut.model_validate(portfolio)
    )


@router.get("")
def get_portfolio(ctx: Context) -> schemas.PortfolioOut:
    return schemas.PortfolioOut.model_validate(investments.portfolio(ctx))


@router.post("", status_code=201)
def create_investment(body: schemas.InvestmentCreate, ctx: Context) -> schemas.PortfolioChange:
    return _change(investments.create(ctx, investments.InvestmentData(**body.model_dump())))


@router.patch("/{investment_id}")
def update_investment(
    investment_id: int, body: schemas.InvestmentUpdate, ctx: Context
) -> schemas.PortfolioChange:
    changes = body.model_dump(exclude_unset=True)
    return _change(investments.update(ctx, investment_id, changes))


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
