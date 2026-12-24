"""CSV import of broker positions. The file text travels in JSON; nothing is stored."""

from fastapi import APIRouter, Depends

from foyer.api import investment_schemas as schemas
from foyer.api.deps import Context, require_session
from foyer.api.middleware import BROKER_IMPORT_PATH, IMPORT_MAX_BODY_BYTES
from foyer.api.problems import ProblemError
from foyer.services import broker_import


def _real_mode_only(ctx: Context) -> None:
    if ctx.settings.demo:
        raise ProblemError(403, "L'import CSV est désactivé en mode démonstration")


router = APIRouter(
    prefix=BROKER_IMPORT_PATH,
    tags=["investments"],
    max_body_size=IMPORT_MAX_BODY_BYTES,
    dependencies=[Depends(require_session), Depends(_real_mode_only)],
)


@router.post("/preview")
def preview_import(body: schemas.BrokerPreviewRequest, ctx: Context) -> schemas.BrokerPreview:
    result = broker_import.preview(
        ctx,
        body.investment_id,
        body.content,
        body.price_date,
        overwrite_newer_price=body.overwrite_newer_price,
    )
    return schemas.BrokerPreview.model_validate(result)


@router.post("/confirm")
def confirm_import(body: schemas.BrokerConfirmRequest, ctx: Context) -> schemas.BrokerResult:
    result = broker_import.confirm(
        ctx,
        body.investment_id,
        body.content,
        body.price_date,
        body.delete_line_ids,
        overwrite_newer_price=body.overwrite_newer_price,
    )
    return schemas.BrokerResult.model_validate(result)
