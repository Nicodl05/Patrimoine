"""Authentication routes."""

from fastapi import APIRouter, Request, Response

from foyer.api import schemas
from foyer.api.deps import (
    SESSION_COOKIE,
    Context,
    CurrentSession,
    clear_session_cookie,
    device_label,
    set_session_cookie,
)
from foyer.api.middleware import MAX_BODY_BYTES
from foyer.auth import tokens
from foyer.services import auth

router = APIRouter(prefix="/api/auth", tags=["auth"], max_body_size=MAX_BODY_BYTES)


def _me(principal: auth.Principal) -> schemas.Me:
    member = schemas.MemberOut(
        id=principal.member_id, name=principal.member_name, color=principal.member_color
    )
    return schemas.Me(member=member, csrf_token=tokens.csrf_token(principal.token))


@router.post("/login")
def login(
    body: schemas.LoginRequest, request: Request, response: Response, ctx: Context
) -> schemas.Me:
    principal = auth.login(
        ctx,
        body.name,
        body.password,
        label=device_label(request, body.device_label),
        previous_token=request.cookies.get(SESSION_COOKIE),
    )
    set_session_cookie(response, principal.token)
    return _me(principal)


@router.post("/logout", status_code=204, response_class=Response)
def logout(response: Response, ctx: Context, principal: CurrentSession) -> None:
    auth.logout(ctx, principal)
    clear_session_cookie(response)


@router.get("/me")
def me(principal: CurrentSession) -> schemas.Me:
    return _me(principal)


@router.get("/sessions")
def list_sessions(ctx: Context, principal: CurrentSession) -> list[schemas.SessionOut]:
    return [
        schemas.SessionOut(
            id=row.id,
            device_label=row.device_label,
            created_at=row.created_at,
            last_seen_at=row.last_seen_at,
            expires_at=row.expires_at,
            current=row.id == principal.session_id,
        )
        for row in auth.list_sessions(ctx, principal.member_id)
    ]


@router.delete("/sessions/{session_id}", status_code=204, response_class=Response)
def revoke_session(
    session_id: int, response: Response, ctx: Context, principal: CurrentSession
) -> None:
    auth.revoke_session(ctx, principal.member_id, session_id)
    if session_id == principal.session_id:
        clear_session_cookie(response)
