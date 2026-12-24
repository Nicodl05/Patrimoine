"""Investment request and response models. Money is integer cents, shares basis points."""

import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from foyer.api.budget_schemas import BudgetMemberOut, Cents, Id, _Out, _Patch, _Request
from foyer.domain.holdings import LineKind, PriceSource
from foyer.domain.investments import AssetClass, InvestmentType, Unassigned, Zone
from foyer.domain.net_worth import WealthClass
from foyer.services.broker_import import Status

# Share of an investment in a bucket; the total of an allocation is checked by the service.
BasisPoints = Annotated[int, Field(strict=True, ge=0, le=10_000)]
# Exact decimals travel as strings, with a dot or a comma: never as JSON numbers.
Quantity = Annotated[str, Field(strict=True, pattern=r"^[0-9]{1,9}([.,][0-9]{1,8})?$")]
Price = Annotated[str, Field(strict=True, pattern=r"^[0-9]{1,9}([.,][0-9]{1,6})?$")]


class ShareWrite(_Request):
    member_id: Id
    share_bp: BasisPoints


# Both members; the service checks that and the total.
Ownership = Annotated[list[ShareWrite], Field(max_length=2)]


class InvestmentCreate(_Request):
    name: str = Field(max_length=200)
    type: InvestmentType
    value_cents: Cents
    owner_id: Id | None = None
    monthly_contribution_cents: Cents = 0
    note: str = Field(default="", max_length=2000)
    zones: dict[Zone, BasisPoints] | None = None
    asset_classes: dict[AssetClass, BasisPoints] | None = None
    purchase_price_cents: Cents | None = None
    ownership: Ownership | None = None


class InvestmentUpdate(_Patch):
    _nullable = frozenset({"owner_id", "purchase_price_cents", "ownership"})

    name: str | None = Field(default=None, max_length=200)
    type: InvestmentType | None = None
    value_cents: Cents | None = None
    owner_id: Id | None = None
    monthly_contribution_cents: Cents | None = None
    note: str | None = Field(default=None, max_length=2000)
    # A given allocation replaces the whole previous one.
    zones: dict[Zone, BasisPoints] | None = None
    asset_classes: dict[AssetClass, BasisPoints] | None = None
    purchase_price_cents: Cents | None = None
    ownership: Ownership | None = None


class LineCreate(_Request):
    kind: LineKind = "security"
    name: str = Field(max_length=200)
    isin: str | None = Field(default=None, max_length=20)
    quantity: Quantity | None = None
    unit_cost: Price | None = None
    last_price: Price | None = None
    price_date: dt.date | None = None
    cash_cents: Cents | None = None


class LineUpdate(_Patch):
    _nullable = frozenset({"isin"})

    name: str | None = Field(default=None, max_length=200)
    isin: str | None = Field(default=None, max_length=20)
    quantity: Quantity | None = None
    unit_cost: Price | None = None
    last_price: Price | None = None
    price_date: dt.date | None = None
    cash_cents: Cents | None = None


class LoanCreate(_Request):
    name: str = Field(max_length=200)
    remaining_cents: Cents
    owner_id: Id | None = None
    monthly_payment_cents: Cents | None = None
    note: str = Field(default="", max_length=2000)
    ownership: Ownership | None = None


class LoanUpdate(_Patch):
    _nullable = frozenset({"owner_id", "monthly_payment_cents", "ownership"})

    name: str | None = Field(default=None, max_length=200)
    remaining_cents: Cents | None = None
    owner_id: Id | None = None
    monthly_payment_cents: Cents | None = None
    note: str | None = Field(default=None, max_length=2000)
    ownership: Ownership | None = None


class BrokerPreviewRequest(_Request):
    investment_id: Id
    content: str
    price_date: dt.date | None = None
    # By default a price dated after `price_date` is kept.
    overwrite_newer_price: bool = False


class BrokerConfirmRequest(BrokerPreviewRequest):
    delete_line_ids: list[Id] = Field(default_factory=list, max_length=500)


class SnapshotWrite(_Request):
    value_cents: Cents


class SnapshotOut(_Out):
    date: dt.date
    value_cents: int


class LineOut(_Out):
    id: int
    kind: LineKind
    name: str
    isin: str | None
    quantity: str | None
    unit_cost: str | None
    last_price: str | None
    price_date: dt.date | None
    price_source: PriceSource | None
    cash_cents: int | None
    value_cents: int
    cost_cents: int | None
    gain_cents: int | None
    gain_bp: int | None


class ShareOut(_Out):
    member_id: int
    share_bp: int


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
    purchase_price_cents: int | None
    wealth_class: WealthClass
    lines: list[LineOut]
    gain_cents: int | None
    gain_bp: int | None
    ownership: list[ShareOut] | None


class LoanOut(_Out):
    id: int
    name: str
    owner_id: int | None
    remaining_cents: int
    monthly_payment_cents: int | None
    note: str
    history: list[SnapshotOut]
    ownership: list[ShareOut] | None
    effective_ownership: list[ShareOut]


class WealthHoldingOut(_Out):
    kind: Literal["investment", "loan"]
    id: int
    name: str
    owner_id: int | None
    value_cents: int
    share_bp: int | None
    change_cents: int | None
    is_new: bool


class WealthClassOut(_Out):
    wealth_class: WealthClass
    value_cents: int
    share_bp: int | None
    change_cents: int | None
    new_count: int
    holdings: list[WealthHoldingOut]


class MemberWorthOut(_Out):
    member_id: int
    assets_cents: int
    debt_cents: int
    net_cents: int


class RealEstateOut(_Out):
    value_cents: int
    debt_cents: int
    equity_cents: int
    purchase_price_cents: int | None


class WealthOut(_Out):
    assets_cents: int
    debt_cents: int
    net_cents: int
    debt_share_bp: int | None
    change_cents: int | None
    new_count: int
    comparable_from: str | None
    classes: list[WealthClassOut]
    members: list[MemberWorthOut]
    real_estate: RealEstateOut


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
    loans: list[LoanOut]
    wealth: WealthOut


class BrokerRowOut(_Out):
    line_number: int
    name: str
    isin: str
    quantity: str | None
    unit_cost: str | None
    last_price: str | None
    value_cents: int | None
    status: Status
    line_id: int | None
    errors: list[str]
    warnings: list[str]


class AbsentLineOut(_Out):
    line_id: int
    name: str
    isin: str
    quantity: str
    value_cents: int


class BrokerPreview(_Out):
    valid: bool
    errors: list[str]
    rows: list[BrokerRowOut]
    absent: list[AbsentLineOut]
    price_date: dt.date
    new_count: int
    changed_count: int
    unchanged_count: int
    current_value_cents: int
    new_value_cents: int
    replaces_manual_value: bool


class BrokerResult(_Out):
    created_count: int
    updated_count: int
    unchanged_count: int
    removed_line_ids: list[int]
    portfolio: PortfolioOut


class PortfolioChange(BaseModel):
    """Answer to every write: the affected item and the recomputed portfolio."""

    id: int
    portfolio: PortfolioOut
