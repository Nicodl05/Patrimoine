"""Budget routes. Every write answers with the recomputed budget."""

from typing import Literal

from fastapi import APIRouter, Depends

from foyer.api import budget_schemas as schemas
from foyer.api.deps import Context, require_session
from foyer.api.middleware import BATCH_MAX_BODY_BYTES, MAX_BODY_BYTES
from foyer.services import budget, budget_batch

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


def _line_data(body: schemas.LineCreate) -> budget.LineData:
    values = body.model_dump(exclude={"fixed_shares", "percent_shares"})
    return budget.LineData(
        fixed_shares=_fixed(body.fixed_shares),
        percent_shares=_percent(body.percent_shares),
        **values,
    )


def _line_changes(body: schemas.LineUpdate) -> dict[str, object]:
    changes = body.model_dump(exclude_unset=True, exclude={"fixed_shares", "percent_shares"})
    if "fixed_shares" in body.model_fields_set:
        changes["fixed_shares"] = _fixed(body.fixed_shares)
    if "percent_shares" in body.model_fields_set:
        changes["percent_shares"] = _percent(body.percent_shares)
    return changes


def _operation(item: schemas.Operation) -> budget_batch.Operation:  # noqa: PLR0911  # one per kind
    match item:
        case schemas.BoxCreateOp(temp_id=temp_id, data=data):
            return budget_batch.CreateBox(temp_id, data.name, data.icon, data.color)
        case schemas.BoxUpdateOp(id=box_id, data=changes):
            return budget_batch.UpdateBox(box_id, changes.name, changes.icon, changes.color)
        case schemas.BoxDeleteOp():
            return budget_batch.DeleteBox(item.id, item.lines, item.target_box_id)
        case schemas.BoxDuplicateOp():
            return budget_batch.DuplicateBox(item.id, item.temp_id)
        case schemas.BoxReorderOp():
            return budget_batch.ReorderBoxes(tuple(item.box_ids))
        case schemas.LineReorderOp():
            return budget_batch.ReorderLines(item.box_id, tuple(item.line_ids))
        case schemas.LineCreateOp():
            return budget_batch.CreateLine(item.temp_id, _line_data(item.data))
        case schemas.LineUpdateOp():
            return budget_batch.UpdateLine(item.id, _line_changes(item.data))
        case schemas.LineDeleteOp():
            return budget_batch.DeleteLine(item.id)


@router.post("/budget/simulate", max_body_size=BATCH_MAX_BODY_BYTES)
def simulate(body: schemas.SimulateRequest, ctx: Context) -> schemas.BudgetOut:
    operations = [_operation(item) for item in body.operations]
    return schemas.BudgetOut.model_validate(budget_batch.simulate(ctx, operations, body.member))


@router.post("/budget/apply", max_body_size=BATCH_MAX_BODY_BYTES)
def apply(body: schemas.ApplyRequest, ctx: Context) -> schemas.BudgetOut:
    operations = [_operation(item) for item in body.operations]
    return schemas.BudgetOut.model_validate(budget_batch.apply(ctx, operations))


@router.post("/boxes", status_code=201)
def create_box(body: schemas.BoxCreate, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.create_box(ctx, body.name, body.icon, body.color))


@router.put("/boxes/order")
def reorder_boxes(body: schemas.BoxOrder, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.reorder_boxes(ctx, body.box_ids))


@router.post("/budget/boxes/{box_id}/lines/reorder")
def reorder_lines(box_id: int, body: schemas.LineOrder, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.reorder_lines(ctx, box_id, body.line_ids))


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
    return _change(budget.create_line(ctx, _line_data(body)))


@router.patch("/lines/{line_id}")
def update_line(line_id: int, body: schemas.LineUpdate, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.update_line(ctx, line_id, _line_changes(body)))


@router.delete("/lines/{line_id}")
def delete_line(line_id: int, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.delete_line(ctx, line_id))


@router.post("/lines/{line_id}/restore")
def restore_line(line_id: int, ctx: Context) -> schemas.BudgetChange:
    return _change(budget.restore_line(ctx, line_id))
