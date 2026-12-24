"""Member settings."""

from fastapi import APIRouter, Request, Response

from foyer.api import schemas
from foyer.api.deps import Context, CurrentSession, device_label, set_session_cookie
from foyer.api.middleware import MAX_BODY_BYTES
from foyer.auth import tokens
from foyer.db.models import Member
from foyer.services import members

router = APIRouter(prefix="/api/members", tags=["members"], max_body_size=MAX_BODY_BYTES)


def _out(member: Member) -> schemas.MemberOut:
    return schemas.MemberOut(id=member.id, name=member.name, color=member.color)


@router.get("")
def list_members(ctx: Context, principal: CurrentSession) -> list[schemas.MemberOut]:
    return [_out(member) for member in members.list_members(ctx.db)]


@router.patch("/{member_id}")
def update_member(
    member_id: int, body: schemas.MemberUpdate, ctx: Context, principal: CurrentSession
) -> schemas.MemberOut:
    """Change a first name or colour.

    A new first name also renames the member's personal placeholder lines still at 0:
    clients must reload `GET /api/budget` afterwards.
    """
    return _out(
        members.update_member(
            ctx.db,
            member_id,
            actor_id=principal.member_id,
            name=body.name,
            color=body.color,
            clock=ctx.clock,
        )
    )


@router.put("/me/password")
def change_password(
    body: schemas.PasswordChange,
    request: Request,
    response: Response,
    ctx: Context,
    principal: CurrentSession,
) -> schemas.Me:
    token = members.change_password(
        ctx.db,
        principal.member_id,
        current=body.current_password,
        new=body.new_password,
        label=device_label(request),
        clock=ctx.clock,
    )
    set_session_cookie(response, token)
    member = schemas.MemberOut(
        id=principal.member_id, name=principal.member_name, color=principal.member_color
    )
    return schemas.Me(member=member, csrf_token=tokens.csrf_token(token))
