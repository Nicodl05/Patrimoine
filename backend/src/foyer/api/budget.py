"""Budget routes. Every write answers with the recomputed budget."""

from typing import Literal

from fastapi import APIRouter, Depends

from foyer.api import budget_schemas as schemas
from foyer.api.deps import Context, require_session
from foyer.api.middleware import MAX_BODY_BYTES
from foyer.services import budget

router = APIRouter(
    prefix="/api",
    tags=["budget"],
    max_body_size=MAX_BODY_BYTES,
    dependencies=[Depends(require_session)],
)


def _change(result: tuple[int | None, budget.Snapshot]) -> schemas.BudgetChange:
    changed, snapshot = result
    return schemas.BudgetChange(id=changed, budget=schemas.BudgetOut.model_validate(snapshot))


def _fixed(shares: list[schemas.FixedShare] | None) -> dict[int, int] | None:
    return None if shares is None else {item.member_id: item.amount_cents for item in shares}


def _percent(shares: list[schemas.PercentShare] | None) -> dict[int, int] | None:
    return None if shares is None else {item.member_id: item.share_bp for item in shares}


@router.get("/budget")
def get_budget(ctx: Context, member: int | None = None) -> schemas.BudgetOut:
    return schemas.BudgetOut.model_validate(budget.snapshot(ctx, member))


@router.post("/boxes", status_code=201)
def create_box(body: schemas.BoxCreate, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.create_box(ctx, body.name, body.icon, body.color))


@router.put("/boxes/order")
def reorder_boxes(body: schemas.BoxOrder, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.reorder_boxes(ctx, body.box_ids))


@router.patch("/boxes/{box_id}")
def update_box(box_id: int, body: schemas.BoxUpdate, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.update_box(ctx, box_id, name=body.name, icon=body.icon, color=body.color))


@router.post("/boxes/{box_id}/duplicate", status_code=201)
def duplicate_box(box_id: int, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.duplicate_box(ctx, box_id))


@router.delete("/boxes/{box_id}")
def delete_box(
    box_id: int,
    ctx: Context,
    lines: Literal["move", "delete"] | None = None,
    target_box_id: int | None = None,
) -> schemas.BudgetChange:
    return _change(budget.delete_box(ctx, box_id, lines=lines, target_box_id=target_box_id))


@router.post("/boxes/{box_id}/restore")
def restore_box(box_id: int, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.restore_box(ctx, box_id))


@router.post("/lines", status_code=201)
def create_line(body: schemas.LineCreate, ctx: Context) -> schemas.BudgetChange:
    values = body.model_dump(exclude={"fixed_shares", "percent_shares"})
    data = budget.LineData(
        fixed_shares=_fixed(body.fixed_shares),
        percent_shares=_percent(body.percent_shares),
        **values,
    )
    return _change(budget.create_line(ctx, data))


@router.patch("/lines/{line_id}")
def update_line(line_id: int, body: schemas.LineUpdate, ctx: Context) -> schemas.BudgetChange:
    changes = body.model_dump(exclude_unset=True, exclude={"fixed_shares", "percent_shares"})
    if "fixed_shares" in body.model_fields_set:
        changes["fixed_shares"] = _fixed(body.fixed_shares)
    if "percent_shares" in body.model_fields_set:
        changes["percent_shares"] = _percent(body.percent_shares)
    return _change(budget.update_line(ctx, line_id, changes))


@router.delete("/lines/{line_id}")
def delete_line(line_id: int, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.delete_line(ctx, line_id))


@router.post("/lines/{line_id}/restore")
def restore_line(line_id: int, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.restore_line(ctx, line_id))
