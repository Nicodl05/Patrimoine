"""Investment request and response models. Money is integer cents, shares basis points."""

import datetime as dt
from typing import Annotated

from pydantic import BaseModel, Field

from foyer.api.budget_schemas import BudgetMemberOut, Cents, Id, _Out, _Patch, _Request
from foyer.domain.investments import AssetClass, InvestmentType, Unassigned, Zone

# Share of an investment in a bucket; the total of an allocation is checked by the service.
BasisPoints = Annotated[int, Field(strict=True, ge=0, le=10_000)]


class InvestmentCreate(_Request):
    name: str = Field(max_length=200)
    type: InvestmentType
    value_cents: Cents
    owner_id: Id | None = None
    monthly_contribution_cents: Cents = 0
    note: str = Field(default="", max_length=2000)
    zones: dict[Zone, BasisPoints] | None = None
    asset_classes: dict[AssetClass, BasisPoints] | None = None


class InvestmentUpdate(_Patch):
    _nullable = frozenset({"owner_id"})

    name: str | None = Field(default=None, max_length=200)
    type: InvestmentType | None = None
    value_cents: Cents | None = None
    owner_id: Id | None = None
    monthly_contribution_cents: Cents | None = None
    note: str | None = Field(default=None, max_length=2000)
    # A given allocation replaces the whole previous one.
    zones: dict[Zone, BasisPoints] | None = None
    asset_classes: dict[AssetClass, BasisPoints] | None = None


class SnapshotWrite(_Request):
    value_cents: Cents


class SnapshotOut(_Out):
    date: dt.date
    value_cents: int


class InvestmentOut(_Out):
    id: int
    name: str
    type: InvestmentType
    owner_id: int | None
    value_cents: int
    monthly_contribution_cents: int
    note: str
    zones: dict[Zone, int]
    asset_classes: dict[AssetClass, int]
    share_bp: int
    history: list[SnapshotOut]


class _AmountsOut(_Out):
    value_cents: int
    monthly_contribution_cents: int
    share_bp: int


class TypeAmountsOut(_AmountsOut):
    type: InvestmentType


class OwnerAmountsOut(_AmountsOut):
    owner_id: int | None


class ZoneAmountsOut(_Out):
    zone: Zone | Unassigned
    value_cents: int
    share_bp: int


class AssetClassAmountsOut(_Out):
    asset_class: AssetClass | Unassigned
    value_cents: int
    share_bp: int


class MemberAmountsOut(_AmountsOut):
    member_id: int
    by_zone: list[ZoneAmountsOut]
    by_asset_class: list[AssetClassAmountsOut]


class MonthTotalOut(_Out):
    month: str
    total_cents: int


class PortfolioOut(_Out):
    """Everything the Invest screen displays."""

    members: list[BudgetMemberOut]
    investments: list[InvestmentOut]
    total_value_cents: int
    total_monthly_contribution_cents: int
    by_type: list[TypeAmountsOut]
    by_owner: list[OwnerAmountsOut]
    member_totals: list[MemberAmountsOut]
    by_zone: list[ZoneAmountsOut]
    by_asset_class: list[AssetClassAmountsOut]
    evolution: list[MonthTotalOut]


class PortfolioChange(BaseModel):
    """Answer to every write: the affected investment and the recomputed portfolio."""

    id: int
    portfolio: PortfolioOut
