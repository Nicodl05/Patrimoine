"""CSV budget import. The file text travels in JSON; nothing is stored between the calls."""

from fastapi import APIRouter, Depends

from foyer.api import budget_schemas as schemas
from foyer.api.deps import Context, require_session
from foyer.api.middleware import IMPORT_MAX_BODY_BYTES, IMPORT_PATH
from foyer.api.problems import ProblemError
from foyer.services import budget_import


def _real_mode_only(ctx: Context) -> None:
    if ctx.settings.demo:
        raise ProblemError(403, "L'import CSV est désactivé en mode démonstration")


router = APIRouter(
    prefix=IMPORT_PATH,
    tags=["budget"],
    max_body_size=IMPORT_MAX_BODY_BYTES,
    dependencies=[Depends(require_session), Depends(_real_mode_only)],
)


@router.post("/preview")
def preview_import(body: schemas.ImportPreviewRequest, ctx: Context) -> schemas.ImportPreview:
    return schemas.ImportPreview.model_validate(budget_import.preview(ctx, body.content))


@router.post("/confirm")
def confirm_import(body: schemas.ImportConfirmRequest, ctx: Context) -> schemas.ImportResult:
    result = budget_import.confirm(
        ctx, body.content, create_missing_boxes=body.create_missing_boxes
    )
    return schemas.ImportResult.model_validate(result)
