"""Encrypted backup download, restore and automatic copies. Request bodies are never logged."""

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager, suppress
from dataclasses import asdict
from functools import partial

from fastapi import APIRouter, Depends, FastAPI, Request, Response
from sqlalchemy import Engine

from foyer.api import schemas
from foyer.api.deps import Context, CurrentSession, clear_session_cookie, require_session
from foyer.api.gate import GateBusyError, RestoreGate, run_to_completion
from foyer.api.middleware import (
    BACKUP_PATH,
    MAX_BODY_BYTES,
    RESTORE_MAX_BODY_BYTES,
)
from foyer.api.problems import ProblemError
from foyer.backup.errors import BackupError, Reason
from foyer.backup.service import StagedRestore
from foyer.db.lock import DataLock
from foyer.services import auto_backup, backup, investments
from foyer.services.context import AppContext
from foyer.services.errors import WrongPasswordError

_PASSPHRASE = "body.passphrase"  # noqa: S105  # a field location
_CONTENT = "body.content_base64"
_BUSY = "Une autre opération est en cours : réessayez dans un instant"
# reason: status, title shown to the user, field
_PROBLEMS: dict[Reason, tuple[int, str, str | None]] = {
    "invalid": (422, "Cette sauvegarde n'est pas utilisable", _CONTENT),
    "format": (422, "Ce fichier n'est pas une sauvegarde Foyer, ou il est incomplet", _CONTENT),
    "passphrase": (422, "Phrase secrète incorrecte, ou fichier endommagé", _PASSPHRASE),
    "weak": (422, "La phrase secrète doit contenir au moins 20 caractères", _PASSPHRASE),
    "common": (422, "Cette phrase secrète est trop courante", _PASSPHRASE),
    "newer": (422, "Cette sauvegarde vient d'une version plus récente de Foyer", _CONTENT),
    "mode": (422, "Une sauvegarde de démonstration ne remplace pas des données réelles", _CONTENT),
    "too_large": (413, "Sauvegarde trop volumineuse", _CONTENT),
    "busy": (429, _BUSY, None),
    "io": (500, "La restauration a échoué : les données sont inchangées", None),
    "unknown": (
        500,
        "La restauration a échoué et l'état des données n'a pas pu être confirmé : "
        "vérifiez-les avant toute saisie",
        None,
    ),
}
_RESPONSES: dict[int | str, dict[str, object]] = {
    403: {"description": "Mot de passe, jeton CSRF ou origine refusés, ou mode démonstration"},
    413: {"description": "Sauvegarde ou requête trop volumineuse"},
    429: {"description": "Trop de tentatives, ou une autre opération est en cours"},
}


def _real_mode_only(ctx: Context) -> None:
    if ctx.settings.demo:
        raise ProblemError(403, "La sauvegarde est désactivée en mode démonstration")


@contextmanager
def _problems() -> Iterator[None]:
    try:
        yield
    except WrongPasswordError:
        # 403, not 401: the session stays valid.
        raise ProblemError(403, "Mot de passe incorrect", fields=["body.password"]) from None
    except BackupError as exc:
        status, title, field = _PROBLEMS[exc.reason]
        headers = {"Retry-After": "5"} if status == 429 else None
        raise ProblemError(status, title, headers, [field] if field else None) from None


router = APIRouter(
    prefix=BACKUP_PATH,
    tags=["backup"],
    dependencies=[Depends(require_session), Depends(_real_mode_only)],
    responses=_RESPONSES,
)


@router.post(
    "/export",
    response_class=Response,
    responses={200: {"content": {"application/octet-stream": {}}}},
    max_body_size=MAX_BODY_BYTES,
)
def export_backup(
    body: schemas.BackupExportRequest, ctx: Context, principal: CurrentSession
) -> Response:
    with _problems():
        blob = backup.export(
            ctx, principal.member_id, password=body.password, passphrase=body.passphrase
        )
    name = f"foyer-{investments.today(ctx).isoformat()}.foyerbak"
    return Response(
        blob,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


# Outside `router`: the status is also answered in demo mode.
status_router = APIRouter(
    prefix=BACKUP_PATH, tags=["backup"], dependencies=[Depends(require_session)]
)


@status_router.get("/status")
def backup_status(request: Request) -> schemas.BackupStatus:
    automatic: auto_backup.AutoBackup = request.app.state.auto_backup
    return schemas.BackupStatus(**asdict(automatic.status()))


async def _backup_loop(automatic: auto_backup.AutoBackup, gate: RestoreGate) -> None:
    """Check at startup, then hourly. The gate slot keeps a restore from overlapping."""
    while True:
        async with gate.shared():
            await run_to_completion(automatic.run_if_due)
        await asyncio.sleep(auto_backup.CHECK_SECONDS)


@asynccontextmanager
async def automatic_backups(app: FastAPI, ctx: AppContext) -> AsyncIterator[None]:
    """Run the backup task while the app serves; demo mode has none."""
    app.state.auto_backup = auto_backup.AutoBackup(ctx)
    if ctx.settings.demo:
        yield
        return
    task = asyncio.create_task(_backup_loop(app.state.auto_backup, app.state.gate))
    try:
        yield
    finally:
        task.cancel()  # a backup being written is waited for
        with suppress(asyncio.CancelledError):
            await task


def _apply_and_close(
    ctx: AppContext, staged: StagedRestore, member_id: int, db_engine: Engine, lock: DataLock
) -> None:
    """Runs in a thread, which owns the staged files until it is done with them."""
    try:
        backup.apply_restore(ctx, staged, member_id, db_engine=db_engine, lock=lock)
    finally:
        staged.close()


@router.post(
    "/restore", status_code=204, response_class=Response, max_body_size=RESTORE_MAX_BODY_BYTES
)
async def restore_backup(
    body: schemas.BackupRestoreRequest,
    request: Request,
    response: Response,
    ctx: Context,
    principal: CurrentSession,
) -> None:
    """Replace all data with the backup. Every session, this one included, is closed."""
    state = request.app.state
    gate: RestoreGate = state.gate
    with _problems():
        # A cancelled request still waits for its thread: the gate must stay closed
        # and the files in place while the thread works.
        staged = await run_to_completion(
            partial(
                backup.stage_restore,
                ctx,
                principal.member_id,
                password=body.password,
                passphrase=body.passphrase,
                content_base64=body.content_base64,
            ),
            discard=StagedRestore.close,
        )
        try:
            async with gate.exclusive():
                await run_to_completion(
                    partial(
                        _apply_and_close,
                        ctx,
                        staged,
                        principal.member_id,
                        state.engine,
                        state.data_lock,
                    )
                )
        except GateBusyError:
            raise BackupError("another operation is running", "busy") from None
        finally:
            staged.close()
    clear_session_cookie(response)
