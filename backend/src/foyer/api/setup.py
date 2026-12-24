"""First launch: create the two members. Unauthenticated, closed once done."""

from collections.abc import Sequence

from fastapi import APIRouter
from sqlalchemy.orm import Session

from foyer.api import schemas
from foyer.api.deps import Context
from foyer.api.middleware import MAX_BODY_BYTES
from foyer.db.models import Member
from foyer.services import defaults, investments, members

router = APIRouter(prefix="/api/setup", tags=["setup"], max_body_size=MAX_BODY_BYTES)


@router.get("")
def setup_status(ctx: Context) -> schemas.SetupStatus:
    return schemas.SetupStatus(required=members.setup_required(ctx.db), demo=ctx.settings.demo)


@router.post("", status_code=201)
def setup(body: schemas.SetupRequest, ctx: Context) -> list[schemas.MemberOut]:
    new = [members.NewMember(item.name, item.color, item.password) for item in body.members]

    def add_defaults(db: Session, household: Sequence[Member]) -> None:
        defaults.add_default_lines(db, household)
        defaults.add_default_investments(db, investments.today(ctx))

    return [
        schemas.MemberOut(id=member.id, name=member.name, color=member.color)
        for member in members.create_household(
            ctx.db,
            new,
            ctx.clock,
            on_created=None if ctx.settings.demo else add_defaults,
        )
    ]
