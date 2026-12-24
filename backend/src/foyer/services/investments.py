"""Investments entered by hand: validated writes and the computed portfolio.

The value of an investment is the sum of its holding lines when it has some, else the
one typed by hand; either way it is recorded in dated snapshots. Deletions are soft,
for undo; old ones are purged at startup.
"""

import logging
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Literal, cast
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from foyer.db.models import (
    Investment,
    InvestmentLine,
    InvestmentSnapshot,
    Loan,
    LoanSnapshot,
    Member,
)
from foyer.domain import amortization, net_worth
from foyer.domain import budget as budget_rules
from foyer.domain import holdings as line_rules
from foyer.domain import investments as rules
from foyer.domain import loans as loan_rules
from foyer.domain.budget import Frequency, monthly_cents, share_bp
from foyer.domain.member_view import HALF_BP, Part, Share, first_part, first_parts
from foyer.importers.budget_csv import MAX_CENTS, ODD_SPACES, fold
from foyer.services.budget import (
    UNDO_RETENTION,
    MemberView,
    SpendingLine,
    check_text,
    check_undoable,
    spending_lines,
)
from foyer.services.context import AppContext
from foyer.services.errors import ConflictError, InvalidInputError, NotFoundError

logger = logging.getLogger(__name__)

NAME_MAX = 80
NOTE_MAX = 500
FIRST_DATE = date(2000, 1, 1)
# Days of the history are those of the household, not UTC ones.
TIMEZONE = ZoneInfo("Europe/Paris")
TYPES_WITHOUT_LINES = (*rules.PASSBOOK_TYPES, "real_estate")


@dataclass(frozen=True)
class PropertyData:
    """Optional details of a property; the surface is a decimal text."""

    purchase_date: date | None = None
    notary_fees_cents: int | None = None
    surface_m2: str | None = None
    home_insurer: str | None = None
    home_insurance_cents: int | None = None
    home_insurance_frequency: Frequency | None = None  # None counts as monthly


@dataclass(frozen=True)
class InvestmentData:
    """The editable fields of an investment."""

    name: str
    type: rules.InvestmentType
    value_cents: int
    owner_id: int | None = None
    monthly_contribution_cents: int = 0
    note: str = ""
    # Basis points per bucket. None stands for the default of the type.
    zones: dict[rules.Zone, int] | None = None
    asset_classes: dict[rules.AssetClass, int] | None = None
    purchase_price_cents: int | None = None  # properties only
    ownership: list[Share] | None = None  # common ones only; None stands for 50/50
    property: PropertyData | None = None  # properties only; replaced as a whole


@dataclass(frozen=True)
class SnapshotView:
    date: date
    value_cents: int


@dataclass(frozen=True)
class LineView:
    id: int
    kind: line_rules.LineKind
    name: str
    isin: str | None
    quantity: str | None
    unit_cost: str | None
    last_price: str | None
    price_date: date | None
    price_source: line_rules.PriceSource | None
    cash_cents: int | None
    value_cents: int
    cost_cents: int | None  # securities only, like the gain
    gain_cents: int | None
    gain_bp: int | None  # None without a cost


@dataclass(frozen=True)
class InvestmentView(InvestmentData):
    id: int = 0
    share_bp: int = 0
    history: tuple[SnapshotView, ...] = ()
    wealth_class: net_worth.WealthClass = "other"
    lines: tuple[LineView, ...] = ()  # securities first, cash last
    gain_cents: int | None = None  # over the securities
    gain_bp: int | None = None
    home_insurance_monthly_cents: int | None = None


@dataclass(frozen=True)
class Repayment:
    """The budget line that repays a loan."""

    line_id: int
    label: str
    monthly_cents: int  # of the line; in a member's view, what they bear of it
    automatic: bool  # found, not chosen


@dataclass(frozen=True)
class RepaymentOption:
    line_id: int
    label: str
    box_name: str


@dataclass(frozen=True)
class LoanView:
    id: int
    name: str
    owner_id: int | None
    remaining_cents: int
    monthly_payment_cents: int | None
    note: str
    history: tuple[SnapshotView, ...]
    ownership: list[Share] | None
    effective_ownership: list[Share]  # what is counted, defaults applied
    lender: str | None
    principal_cents: int | None
    rate_bp: int | None
    start_date: date | None
    duration_months: int | None
    borrower_insurer: str | None
    borrower_insurance_cents: int | None
    balance_mode: loan_rules.BalanceMode
    computed: amortization.Computed | None  # None while the inputs are incomplete
    repayment_line_id: int | None  # the choice; kept while its line is deleted
    repayment: Repayment | None


@dataclass(frozen=True)
class WealthHolding:
    kind: Literal["investment", "loan"]
    id: int
    name: str
    owner_id: int | None
    value_cents: int
    share_bp: int | None
    change_cents: int | None
    is_new: bool


@dataclass(frozen=True)
class ClassView:
    wealth_class: net_worth.WealthClass
    value_cents: int
    share_bp: int | None
    change_cents: int | None
    new_count: int
    holdings: list[WealthHolding]


@dataclass(frozen=True)
class MemberWorthView(net_worth.MemberWorth):
    member_id: int


@dataclass(frozen=True)
class WealthView:
    assets_cents: int
    debt_cents: int
    net_cents: int
    debt_share_bp: int | None
    change_cents: int | None
    new_count: int
    comparable_from: str | None
    classes: list[ClassView]
    members: list[MemberWorthView]
    real_estate: net_worth.RealEstate


@dataclass(frozen=True)
class TypeAmounts(rules.Amounts):
    type: rules.InvestmentType


@dataclass(frozen=True)
class OwnerAmounts(rules.Amounts):
    owner_id: int | None


@dataclass(frozen=True)
class ZoneAmounts:
    zone: rules.Zone | rules.Unassigned
    value_cents: int
    share_bp: int


@dataclass(frozen=True)
class AssetClassAmounts:
    asset_class: rules.AssetClass | rules.Unassigned
    value_cents: int
    share_bp: int


@dataclass(frozen=True)
class MemberAmounts(rules.Amounts):
    member_id: int
    by_zone: list[ZoneAmounts]
    by_asset_class: list[AssetClassAmounts]


@dataclass(frozen=True)
class Portfolio:
    members: list[MemberView]
    investments: list[InvestmentView]
    total_value_cents: int
    total_monthly_contribution_cents: int
    by_type: list[TypeAmounts]
    by_owner: list[OwnerAmounts]
    member_totals: list[MemberAmounts]
    by_zone: list[ZoneAmounts]
    by_asset_class: list[AssetClassAmounts]
    evolution: list[rules.MonthTotal]
    loans: list[LoanView]
    repayment_line_options: list[RepaymentOption]
    wealth: WealthView


def today(ctx: AppContext) -> date:
    return ctx.clock().astimezone(TIMEZONE).date()


def member_ids(db: Session) -> list[int]:
    """Ids of the members; the first one is the first of every pair."""
    return list(db.scalars(select(Member.id).order_by(Member.id)))


def shares(ids: list[int], first_bp: int) -> list[Share]:
    return [
        Share(member_id=member, share_bp=bp)
        for member, bp in zip(ids, (first_bp, rules.FULL_BP - first_bp), strict=True)
    ]


def stored_shares(ids: list[int], first_bp: int | None) -> list[Share] | None:
    return None if first_bp is None else shares(ids, first_bp)


def first_bp_of(ids: list[int], ownership: list[Share] | None) -> int | None:
    """What is stored of a checked ownership."""
    if ownership is None:
        return None
    return next(item["share_bp"] for item in ownership if item["member_id"] == ids[0])


def check_ownership(db: Session, owner_id: int | None, ownership: list[Share] | None) -> None:
    if ownership is None:
        return
    if owner_id is not None:
        raise InvalidInputError("La répartition ne concerne que les biens communs", "ownership")
    if sorted(item["member_id"] for item in ownership) != member_ids(db):
        raise InvalidInputError("Indiquez la part de chacun des deux membres", "ownership")
    if (
        any(item["share_bp"] < 0 for item in ownership)
        or sum(item["share_bp"] for item in ownership) != rules.FULL_BP
    ):
        raise InvalidInputError("La somme des parts doit être égale à 100 %", "ownership")


def _data(row: Investment, ids: list[int]) -> InvestmentData:
    return InvestmentData(
        name=row.name,
        type=cast("rules.InvestmentType", row.type),
        value_cents=row.value_cents,
        owner_id=row.owner_id,
        monthly_contribution_cents=row.monthly_contribution_cents,
        note=row.note,
        zones=cast("dict[rules.Zone, int]", dict(row.zones)),
        asset_classes=cast("dict[rules.AssetClass, int]", dict(row.asset_classes)),
        purchase_price_cents=row.purchase_price_cents,
        ownership=stored_shares(ids, row.ownership_first_bp),
        property=_property(row),
    )


def _property(row: Investment) -> PropertyData | None:
    details = PropertyData(
        purchase_date=row.purchase_date,
        notary_fees_cents=row.notary_fees_cents,
        surface_m2=row.surface_m2,
        home_insurer=row.home_insurer,
        home_insurance_cents=row.home_insurance_cents,
        home_insurance_frequency=cast("Frequency | None", row.home_insurance_frequency),
    )
    return None if details == PropertyData() else details


def _home_insurance_monthly(details: PropertyData | None) -> int | None:
    if details is None or details.home_insurance_cents is None:
        return None
    return monthly_cents(
        details.home_insurance_cents, details.home_insurance_frequency or "monthly"
    )


def live_lines(db: Session, investment_id: int) -> list[InvestmentLine]:
    query = select(InvestmentLine).where(
        InvestmentLine.investment_id == investment_id, InvestmentLine.deleted_at.is_(None)
    )
    # "security" sorts after "cash": descending order puts the cash last.
    return list(db.scalars(query.order_by(InvestmentLine.kind.desc(), InvestmentLine.id)))


def line_amounts(row: InvestmentLine) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
    """Quantity, unit cost and last price; None for one that cannot be read."""
    return (
        line_rules.stored_decimal(row.quantity, line_rules.QUANTITY_PLACES),
        line_rules.stored_decimal(row.unit_cost, line_rules.PRICE_PLACES),
        line_rules.stored_decimal(row.last_price, line_rules.PRICE_PLACES),
    )


def line_is_readable(row: InvestmentLine) -> bool:
    return row.kind == "cash" or None not in line_amounts(row)


def line_value_cents(row: InvestmentLine) -> int:
    """A security whose quantity or price cannot be read counts for 0."""
    if row.kind == "cash":
        return row.cash_cents or 0
    quantity, _, price = line_amounts(row)
    if quantity is None or price is None:
        return 0
    return line_rules.amount_cents(quantity, price)


def _line_view(row: InvestmentLine) -> LineView:
    value = line_value_cents(row)
    cost = gain = None
    quantity, unit_cost, last_price = line_amounts(row)
    if quantity is not None and unit_cost is not None and last_price is not None:
        cost = line_rules.amount_cents(quantity, unit_cost)
        gain = value - cost
    elif row.kind != "cash":
        logger.warning("Holding line %s has an unreadable quantity or price", row.id)
    return LineView(
        id=row.id,
        kind=cast("line_rules.LineKind", row.kind),
        name=row.name,
        isin=row.isin,
        quantity=None if quantity is None else row.quantity,
        unit_cost=None if unit_cost is None else row.unit_cost,
        last_price=None if last_price is None else row.last_price,
        price_date=row.price_date,
        price_source=cast("line_rules.PriceSource | None", row.price_source),
        cash_cents=row.cash_cents,
        value_cents=value,
        cost_cents=cost,
        gain_cents=gain,
        gain_bp=None if gain is None or cost is None else line_rules.gain_bp(gain, cost),
    )


@dataclass(frozen=True)
class _Cut:
    """How one member's part of an investment or a loan is taken."""

    first_bp: int
    index: int  # 0 or 1: the member
    up: bool  # rounding of the first member's part

    def of(self, value: int) -> int:
        first = first_part(value, self.first_bp, self.up)
        return first if self.index == 0 else value - first


def _cuts(values: list[int], bps: list[int], index: int) -> tuple[list[_Cut], list[int]]:
    """A cut per item, and the member's part of each value; see `first_parts`."""
    parts: list[Part] = first_parts(list(zip(values, bps, strict=True)))
    cuts = [_Cut(bp, index, part.up) for bp, part in zip(bps, parts, strict=True)]
    owned = [
        part.cents if index == 0 else value - part.cents
        for value, part in zip(values, parts, strict=True)
    ]
    return cuts, owned


def _cut_lines(lines: tuple[LineView, ...], cut: _Cut) -> tuple[LineView, ...]:
    """The member's part of value, cost and gain of each line; what was typed stays."""
    parts = first_parts([(line.value_cents, cut.first_bp) for line in lines], cut.up)
    result = []
    for line, part in zip(lines, parts, strict=True):
        value = part.cents if cut.index == 0 else line.value_cents - part.cents
        cost = None
        if line.cost_cents is not None:
            cost = replace(cut, up=part.up).of(line.cost_cents)
        gain = None if cost is None else value - cost
        bp = None if gain is None or cost is None else line_rules.gain_bp(gain, cost)
        result.append(
            replace(line, value_cents=value, cost_cents=cost, gain_cents=gain, gain_bp=bp)
        )
    return tuple(result)


def _investment_view(
    db: Session,
    row: Investment,
    data: InvestmentData,
    *,
    total: int,
    history: list[tuple[date, int]],
    cut: _Cut | None,
) -> InvestmentView:
    """`data` holds the values counted; `cut` is set when they are a member's part."""
    lines = tuple(_line_view(line) for line in live_lines(db, row.id))
    if cut is not None:
        lines = _cut_lines(lines, cut)
    costs = [line.cost_cents for line in lines if line.cost_cents is not None]
    gain = sum(line.gain_cents or 0 for line in lines) if costs else None
    return InvestmentView(
        **{**asdict(data), "property": data.property},
        home_insurance_monthly_cents=_home_insurance_monthly(data.property),
        id=row.id,
        share_bp=share_bp(data.value_cents, total),
        history=tuple(SnapshotView(*point) for point in history),
        wealth_class=net_worth.class_of(data.type),
        lines=lines,
        gain_cents=gain,
        gain_bp=None if gain is None else line_rules.gain_bp(gain, sum(costs)),
    )


def _default_loan_bp(properties: list[Investment]) -> int:
    """A loan follows the only property when it is common, else it is 50/50."""
    if len(properties) == 1 and properties[0].owner_id is None:
        first_bp = properties[0].ownership_first_bp
        if first_bp is not None:
            return first_bp
    return HALF_BP


def loan_terms(row: Loan) -> amortization.Terms | None:
    """What the computation needs, or None while something is missing."""
    if (
        row.principal_cents is None
        or row.rate_bp is None
        or row.start_date is None
        or row.duration_months is None
    ):
        return None
    return amortization.Terms(row.principal_cents, row.rate_bp, row.start_date, row.duration_months)


def _repaying(
    chosen: int | None, lines: list[SpendingLine]
) -> tuple[budget_rules.Line, bool] | None:
    """The chosen line while it lives, else the only repayment line; True if found."""
    for line in lines:
        if line.rule.id == chosen:
            return line.rule, False
    found = [
        line.rule
        for line in lines
        if line.rule.kind == "housing" and loan_rules.is_repayment_label(fold(line.rule.name))
    ]
    return (found[0], True) if len(found) == 1 else None


def _loans(
    db: Session,
    ids: list[int],
    default_bp: int,
    day: date,
    *,
    incomes: budget_rules.Pair,
    lines: list[SpendingLine],
    index: int | None,
) -> list[LoanView]:
    histories: dict[int, list[tuple[date, int]]] = {}
    for item in db.scalars(select(LoanSnapshot).order_by(LoanSnapshot.on_date)):
        histories.setdefault(item.loan_id, []).append((item.on_date, item.remaining_cents))
    query = select(Loan).where(Loan.deleted_at.is_(None)).order_by(Loan.id)

    def effective(row: Loan, line: budget_rules.Line | None) -> int:
        """Owner, else typed shares, else those of the repayment line, else the default."""
        if row.owner_id is not None:
            return rules.FULL_BP if row.owner_id == ids[0] else 0
        if row.ownership_first_bp is not None:
            return row.ownership_first_bp
        bp = None if line is None else budget_rules.first_member_bp(line, incomes)
        return default_bp if bp is None else bp

    def repayment(line: budget_rules.Line, automatic: bool) -> Repayment:
        monthly = (
            monthly_cents(line.amount_cents, line.frequency)
            if index is None
            else budget_rules.line_shares(line, incomes)[index]
        )
        return Repayment(line.id, line.name, monthly, automatic)

    def view(row: Loan) -> LoanView:
        terms = loan_terms(row)
        computed = None if terms is None else amortization.compute(terms, day)
        found = _repaying(row.repayment_line_id, lines)
        history = histories.get(row.id, [])
        remaining = row.remaining_cents
        payment = row.monthly_payment_cents
        if row.balance_mode == "auto" and terms is not None and computed is not None:
            remaining = computed.remaining_cents
            payment = computed.monthly_payment_cents
            # Computed, never stored: it follows a correction of the terms.
            since = row.auto_since or day
            history = [point for point in history if point[0] < since]
            history += amortization.history(terms, since, day)
        return LoanView(
            id=row.id,
            name=row.name,
            owner_id=row.owner_id,
            remaining_cents=remaining,
            monthly_payment_cents=payment,
            note=row.note,
            history=tuple(SnapshotView(*point) for point in history),
            ownership=stored_shares(ids, row.ownership_first_bp),
            effective_ownership=shares(ids, effective(row, None if found is None else found[0])),
            lender=row.lender,
            principal_cents=row.principal_cents,
            rate_bp=row.rate_bp,
            start_date=row.start_date,
            duration_months=row.duration_months,
            borrower_insurer=row.borrower_insurer,
            borrower_insurance_cents=row.borrower_insurance_cents,
            balance_mode=cast("loan_rules.BalanceMode", row.balance_mode),
            computed=computed,
            repayment_line_id=row.repayment_line_id,
            repayment=None if found is None else repayment(*found),
        )

    return [view(row) for row in db.scalars(query)]


def _first_bp(row: Investment, first_member: int) -> int:
    """Share of the first member, whoever owns the investment."""
    if row.owner_id is not None:
        return rules.FULL_BP if row.owner_id == first_member else 0
    return HALF_BP if row.ownership_first_bp is None else row.ownership_first_bp


def _cut_optional(cut: _Cut, value: int | None) -> int | None:
    return None if value is None else cut.of(value)


def _cut_computed(
    cut: _Cut, computed: amortization.Computed | None
) -> amortization.Computed | None:
    if computed is None:
        return None
    principal = computed.remaining_cents + computed.repaid_cents
    remaining = cut.of(computed.remaining_cents)
    return replace(
        computed,
        monthly_payment_cents=cut.of(computed.monthly_payment_cents),
        remaining_cents=remaining,
        repaid_cents=cut.of(principal) - remaining,
        interest_remaining_cents=cut.of(computed.interest_remaining_cents),
    )


def _member_investments(
    rows: list[Investment],
    items: dict[int, InvestmentData],
    histories: dict[int, list[tuple[date, int]]],
    bps: dict[int, int],
    index: int,
) -> dict[int, _Cut]:
    """Keep the member's part of each investment, in place; return how it was taken."""
    keys = [row.id for row in rows]
    weights = [bps[key] for key in keys]
    cuts, values = _cuts([items[key].value_cents for key in keys], weights, index)
    _, monthly = _cuts([items[key].monthly_contribution_cents for key in keys], weights, index)
    for key, cut, value, contribution in zip(keys, cuts, values, monthly, strict=True):
        item = items[key]
        details = item.property
        if details is not None:
            details = replace(
                details,
                notary_fees_cents=_cut_optional(cut, details.notary_fees_cents),
                home_insurance_cents=_cut_optional(cut, details.home_insurance_cents),
            )
        items[key] = replace(
            item,
            value_cents=value,
            monthly_contribution_cents=contribution,
            purchase_price_cents=_cut_optional(cut, item.purchase_price_cents),
            property=details,
        )
        # Same direction over time, so that an unchanged value shows no change.
        histories[key] = [(day, cut.of(amount)) for day, amount in histories[key]]
    return dict(zip(keys, cuts, strict=True))


def _first_loan_bp(loan: LoanView, first_member: int) -> int:
    return next(
        item["share_bp"] for item in loan.effective_ownership if item["member_id"] == first_member
    )


def _member_loans(loans: list[LoanView], ids: list[int], index: int) -> list[LoanView]:
    """Own loans, plus the member's share of the common ones."""
    own = [loan for loan in loans if loan.owner_id in (None, ids[index])]
    cuts, remaining = _cuts(
        [loan.remaining_cents for loan in own],
        [_first_loan_bp(loan, ids[0]) for loan in own],
        index,
    )
    result = []
    for loan, cut, value in zip(own, cuts, remaining, strict=True):
        result.append(
            replace(
                loan,
                remaining_cents=value,
                monthly_payment_cents=_cut_optional(cut, loan.monthly_payment_cents),
                principal_cents=_cut_optional(cut, loan.principal_cents),
                borrower_insurance_cents=_cut_optional(cut, loan.borrower_insurance_cents),
                computed=_cut_computed(cut, loan.computed),
                history=tuple(
                    SnapshotView(point.date, cut.of(point.value_cents)) for point in loan.history
                ),
            )
        )
    return result


def _wealth(
    ids: list[int],
    index: int | None,
    *,
    rows: list[Investment],
    items: dict[int, InvestmentData],
    histories: dict[int, list[tuple[date, int]]],
    loans: list[LoanView],
    bps: dict[int, int],
    day: date,
) -> WealthView:
    def owner(owner_id: int | None) -> int | None:
        if index is not None:  # only the member's part is left
            return index
        return None if owner_id is None else ids.index(owner_id)

    positions = [
        net_worth.Position(
            row.id,
            net_worth.class_of(items[row.id].type),
            owner(row.owner_id),
            items[row.id].value_cents,
            histories[row.id],
            items[row.id].purchase_price_cents,
            bps[row.id],
        )
        for row in rows
    ]
    positions += [
        net_worth.Position(
            loan.id,
            "loan",
            owner(loan.owner_id),
            loan.remaining_cents,
            [(point.date, point.value_cents) for point in loan.history],
            first_bp=_first_loan_bp(loan, ids[0]),
        )
        for loan in loans
    ]
    result = net_worth.summarise(positions, day)
    names = {("investment", row.id): (row.name, row.owner_id) for row in rows}
    names |= {("loan", loan.id): (loan.name, loan.owner_id) for loan in loans}
    classes = []
    for group in result.classes:
        kind: Literal["investment", "loan"] = (
            "loan" if group.wealth_class == "loan" else "investment"
        )
        classes.append(
            ClassView(
                wealth_class=group.wealth_class,
                value_cents=group.value_cents,
                share_bp=group.share_bp,
                change_cents=group.change_cents,
                new_count=group.new_count,
                holdings=[
                    WealthHolding(
                        kind=kind,
                        name=names[kind, item.id][0],
                        owner_id=names[kind, item.id][1],
                        **asdict(item),
                    )
                    for item in group.positions
                ],
            )
        )
    return WealthView(
        assets_cents=result.assets_cents,
        debt_cents=result.debt_cents,
        net_cents=result.net_cents,
        debt_share_bp=result.debt_share_bp,
        change_cents=result.change_cents,
        new_count=result.new_count,
        comparable_from=result.comparable_from,
        real_estate=result.real_estate,
        classes=classes,
        members=[
            MemberWorthView(member_id=member, **asdict(worth))
            for member, worth in zip(ids, result.members, strict=True)
        ],
    )


def _history(db: Session, investment_id: int) -> list[InvestmentSnapshot]:
    query = select(InvestmentSnapshot).where(InvestmentSnapshot.investment_id == investment_id)
    return list(db.scalars(query.order_by(InvestmentSnapshot.on_date)))


def latest_day(db: Session, investment_id: int) -> date:
    """Day of the latest snapshot; every investment has at least one."""
    return _history(db, investment_id)[-1].on_date


def _zones(exposure: rules.Exposure) -> list[ZoneAmounts]:
    return [ZoneAmounts(item.key, item.value_cents, item.share_bp) for item in exposure.by_zone]


def _asset_classes(exposure: rules.Exposure) -> list[AssetClassAmounts]:
    return [
        AssetClassAmounts(item.key, item.value_cents, item.share_bp)
        for item in exposure.by_asset_class
    ]


def _rule_holding(data: InvestmentData, owner: int | None, first_bp: int) -> rules.Holding:
    return rules.Holding(
        type=data.type,
        owner=owner,
        value_cents=data.value_cents,
        monthly_contribution_cents=data.monthly_contribution_cents,
        zones=data.zones or {},
        asset_classes=data.asset_classes or {},
        first_bp=first_bp,
    )


def _member_amounts(member: int, value: rules.Amounts, exposure: rules.Exposure) -> MemberAmounts:
    return MemberAmounts(
        member_id=member,
        by_zone=_zones(exposure),
        by_asset_class=_asset_classes(exposure),
        **asdict(value),
    )


def read_portfolio(db: Session, day: date, member_id: int | None = None) -> Portfolio:
    """The household portfolio, or one member's part: own plus their share of the common."""
    members = list(db.scalars(select(Member).order_by(Member.id)))
    ids = [member.id for member in members]
    if member_id is not None and member_id not in ids:
        raise NotFoundError
    index = None if member_id is None else ids.index(member_id)
    query = select(Investment).where(Investment.deleted_at.is_(None)).order_by(Investment.id)
    if member_id is not None:
        query = query.where((Investment.owner_id == member_id) | Investment.owner_id.is_(None))
    rows = list(db.scalars(query))
    properties = list(
        db.scalars(
            select(Investment).where(
                Investment.deleted_at.is_(None), Investment.type == "real_estate"
            )
        )
    )
    items = {row.id: _data(row, ids) for row in rows}
    # Share of the first member in each investment, personal ones included.
    bps = {row.id: _first_bp(row, ids[0]) for row in rows}
    histories: dict[int, list[tuple[date, int]]] = {row.id: [] for row in rows}
    for item in db.scalars(select(InvestmentSnapshot).order_by(InvestmentSnapshot.on_date)):
        if item.investment_id in histories:
            histories[item.investment_id].append((item.on_date, item.value_cents))
    incomes, lines = spending_lines(db)
    loans = _loans(
        db, ids, _default_loan_bp(properties), day, incomes=incomes, lines=lines, index=index
    )
    cuts: dict[int, _Cut] = {}
    if index is not None:
        cuts = _member_investments(rows, items, histories, bps, index)
        loans = _member_loans(loans, ids, index)

    holdings = [
        _rule_holding(
            items[row.id],
            None if row.owner_id is None else ids.index(row.owner_id),
            bps[row.id],
        )
        for row in rows
    ]
    result = rules.breakdown(holdings)
    totals = list(zip(ids, result.members, result.member_exposure, strict=True))
    if index is not None:
        # Everything left belongs to the member; breakdown() would share the common again.
        mine = rules.breakdown([replace(holding, owner=index) for holding in holdings])
        nothing = rules.breakdown([])
        totals = [
            (member, source.members[position], source.member_exposure[position])
            for position, member in enumerate(ids)
            for source in (mine if position == index else nothing,)
        ]
    return Portfolio(
        loans=loans,
        repayment_line_options=[
            RepaymentOption(line.rule.id, line.rule.name, line.box_name) for line in lines
        ],
        wealth=_wealth(
            ids,
            index,
            rows=rows,
            items=items,
            histories=histories,
            loans=loans,
            bps=bps,
            day=day,
        ),
        members=[MemberView(m.id, m.name, m.color) for m in members],
        investments=[
            _investment_view(
                db,
                row,
                items[row.id],
                total=result.total.value_cents,
                history=histories[row.id],
                cut=cuts.get(row.id),
            )
            for row in rows
        ],
        total_value_cents=result.total.value_cents,
        total_monthly_contribution_cents=result.total.monthly_contribution_cents,
        by_type=[TypeAmounts(type=kind, **asdict(value)) for kind, value in result.by_type],
        by_owner=[
            OwnerAmounts(owner_id=owner, **asdict(value))
            for owner, value in zip((*ids, None), result.by_owner, strict=True)
        ],
        member_totals=[_member_amounts(*total) for total in totals],
        by_zone=_zones(result.exposure),
        by_asset_class=_asset_classes(result.exposure),
        evolution=rules.monthly_series(list(histories.values()), day),
    )


def portfolio(ctx: AppContext, member_id: int | None = None) -> Portfolio:
    with ctx.db.begin() as db:
        return read_portfolio(db, today(ctx), member_id)


def get_investment(db: Session, investment_id: int) -> Investment:
    row = db.get(Investment, investment_id)
    if row is None or row.deleted_at is not None:
        raise NotFoundError
    return row


def _allocation[K: str](values: Mapping[K, int], location: str) -> dict[K, int]:
    """Drop empty buckets and refuse more than 100 %."""
    if any(value < 0 for value in values.values()) or sum(values.values()) > rules.FULL_BP:
        raise InvalidInputError("La répartition ne peut pas dépasser 100 %", location)
    return {key: value for key, value in values.items() if value}


def optional_text(value: str | None, label: str, location: str) -> str | None:
    """A free optional field; blank means none."""
    if value is None or not value.translate(ODD_SPACES).strip():
        return None
    return check_text(value, NAME_MAX, label, location)


def _normalise_property(details: PropertyData, day: date) -> PropertyData:
    bought = details.purchase_date
    if bought is not None and not loan_rules.FIRST_DAY <= bought <= day:
        raise InvalidInputError(
            "La date d'achat doit être comprise entre 1900 et aujourd'hui", "property.purchase_date"
        )
    surface = details.surface_m2
    if surface is not None:
        number = line_rules.stored_decimal(surface.replace(",", "."), rules.SURFACE_PLACES)
        if number is None or number <= 0:
            raise InvalidInputError("Surface invalide", "property.surface_m2")
        surface = line_rules.plain(number)
    return replace(
        details,
        surface_m2=surface,
        home_insurer=optional_text(details.home_insurer, "L'assureur", "property.home_insurer"),
    )


def _default_asset_classes(kind: rules.InvestmentType) -> dict[rules.AssetClass, int]:
    if kind in ("scpi", "real_estate"):
        return {"real_estate": rules.FULL_BP}
    if kind in rules.PASSBOOK_TYPES:
        return {"cash": rules.FULL_BP}
    return {}


def _normalise(db: Session, data: InvestmentData, day: date) -> InvestmentData:
    name = check_text(data.name, NAME_MAX, "Le nom du placement", "name")
    note = data.note.translate(ODD_SPACES).strip()
    if len(note) > NOTE_MAX:
        raise InvalidInputError(f"La note est limitée à {NOTE_MAX} caractères", "note")
    if data.owner_id is not None and db.get(Member, data.owner_id) is None:
        raise InvalidInputError("Ce membre n'existe pas", "owner_id")
    if data.owner_id is None and data.type in rules.PERSONAL_TYPES:
        raise InvalidInputError("Un Livret Jeune appartient à un seul membre", "owner_id")
    check_ownership(db, data.owner_id, data.ownership)
    zones = data.zones
    if zones is None:
        zones = {"france": rules.FULL_BP} if data.type in rules.PASSBOOK_TYPES else {}
    asset_classes = data.asset_classes
    if asset_classes is None:
        asset_classes = _default_asset_classes(data.type)
    return replace(
        data,
        name=name,
        note=note,
        purchase_price_cents=data.purchase_price_cents if data.type == "real_estate" else None,
        zones=_allocation(zones, "zones"),
        asset_classes=_allocation(asset_classes, "asset_classes"),
        property=None
        if data.type != "real_estate" or data.property is None
        else _normalise_property(data.property, day),
    )


def _apply(row: Investment, data: InvestmentData, ids: list[int]) -> None:
    row.name = data.name
    row.type = data.type
    row.value_cents = data.value_cents
    row.owner_id = data.owner_id
    row.monthly_contribution_cents = data.monthly_contribution_cents
    row.note = data.note
    row.zones = cast("dict[str, int]", dict(data.zones or {}))
    row.asset_classes = cast("dict[str, int]", dict(data.asset_classes or {}))
    row.purchase_price_cents = data.purchase_price_cents
    row.ownership_first_bp = first_bp_of(ids, data.ownership)
    for field, value in asdict(data.property or PropertyData()).items():
        setattr(row, field, value)


def with_property(fields: dict[str, object]) -> dict[str, object]:
    """Turn the received details of a property into `PropertyData`."""
    details = fields.get("property")
    if not isinstance(details, dict):
        return fields
    return {**fields, "property": PropertyData(**details)}


def with_cleared_ownership(changes: dict[str, object]) -> dict[str, object]:
    """Giving an owner drops the shares, unless the same change also sends some."""
    if changes.get("owner_id") is None:
        return changes
    return {"ownership": None, **changes}


def record(db: Session, investment_id: int, day: date, value_cents: int) -> None:
    """One snapshot per day: the last value wins."""
    for item in _history(db, investment_id):
        if item.on_date == day:
            item.value_cents = value_cents
            break
    else:
        db.add(
            InvestmentSnapshot(investment_id=investment_id, on_date=day, value_cents=value_cents)
        )
    db.flush()


def add_investment(db: Session, data: InvestmentData, day: date) -> Investment:
    """Add an investment with the first point of its history, dated `day`."""
    row = Investment()
    _apply(row, _normalise(db, data, day), member_ids(db))
    db.add(row)
    db.flush()
    record(db, row.id, day, row.value_cents)
    return row


def create(ctx: AppContext, data: InvestmentData) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = add_investment(db, data, today(ctx))
        return row.id, read_portfolio(db, today(ctx))


def update(
    ctx: AppContext, investment_id: int, changes: dict[str, object]
) -> tuple[int, Portfolio]:
    """Apply a partial change; a new value is recorded in today's snapshot."""
    with ctx.db.begin() as db:
        row = get_investment(db, investment_id)
        previous = row.value_cents
        ids = member_ids(db)
        merged = replace(_data(row, ids), **with_cleared_ownership(with_property(changes)))  # type: ignore[arg-type]
        data = _normalise(db, merged, today(ctx))
        if live_lines(db, row.id):
            if data.value_cents != previous:
                raise InvalidInputError("La valeur vient des lignes : modifiez-les", "value_cents")
            if data.type in TYPES_WITHOUT_LINES:
                raise InvalidInputError("Ce type ne peut pas avoir de lignes", "type")
        _apply(row, data, ids)
        db.flush()
        if row.value_cents != previous:
            record(db, row.id, today(ctx), row.value_cents)
        return row.id, read_portfolio(db, today(ctx))


def deposit(ctx: AppContext, investment_id: int, amount_cents: int) -> tuple[int, Portfolio]:
    """Add money, or withdraw it with a negative amount, into today's snapshot."""
    with ctx.db.begin() as db:
        row = get_investment(db, investment_id)
        if live_lines(db, row.id):
            raise InvalidInputError("La valeur vient des lignes : modifiez-les", "amount_cents")
        value = row.value_cents + amount_cents
        if value < 0:
            raise InvalidInputError("Le retrait dépasse la valeur disponible", "amount_cents")
        if value > MAX_CENTS:
            raise InvalidInputError("Montant trop élevé", "amount_cents")
        row.value_cents = value
        record(db, row.id, today(ctx), value)
        return row.id, read_portfolio(db, today(ctx))


def soft_delete(ctx: AppContext, investment_id: int) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = get_investment(db, investment_id)
        row.deleted_at = ctx.clock()
        db.flush()
        return row.id, read_portfolio(db, today(ctx))


def restore(ctx: AppContext, investment_id: int) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = db.get(Investment, investment_id)
        if row is None:
            raise NotFoundError
        if row.deleted_at is not None:
            check_undoable(row.deleted_at, ctx.clock())
            row.deleted_at = None
            db.flush()
        return row.id, read_portfolio(db, today(ctx))


def _check_history_edit(db: Session, row: Investment, day: date) -> None:
    """With lines, only the days before the latest snapshot can be corrected."""
    if live_lines(db, row.id) and day >= _history(db, row.id)[-1].on_date:
        raise ConflictError("La valeur actuelle vient des lignes : modifiez-les")


def _follow_latest(db: Session, row: Investment) -> None:
    if live_lines(db, row.id):
        return
    row.value_cents = _history(db, row.id)[-1].value_cents
    db.flush()


def set_snapshot(
    ctx: AppContext, investment_id: int, day: date, value_cents: int
) -> tuple[int, Portfolio]:
    """Correct, or add, the value of a day that is not in the future."""
    if not FIRST_DATE <= day <= today(ctx):
        raise InvalidInputError("La date doit être comprise entre 2000 et aujourd'hui", "date")
    with ctx.db.begin() as db:
        row = get_investment(db, investment_id)
        _check_history_edit(db, row, day)
        record(db, row.id, day, value_cents)
        _follow_latest(db, row)
        return row.id, read_portfolio(db, today(ctx))


def delete_snapshot(ctx: AppContext, investment_id: int, day: date) -> tuple[int, Portfolio]:
    with ctx.db.begin() as db:
        row = get_investment(db, investment_id)
        history = _history(db, row.id)
        item = next((item for item in history if item.on_date == day), None)
        if item is None:
            raise NotFoundError
        if len(history) == 1:
            raise ConflictError("Un placement doit garder au moins une valeur dans son historique")
        _check_history_edit(db, row, day)
        db.delete(item)
        db.flush()
        _follow_latest(db, row)
        return row.id, read_portfolio(db, today(ctx))


def startup_purge(ctx: AppContext) -> None:
    """Drop what was deleted too long ago to be undone; snapshots and lines cascade."""
    limit = ctx.clock() - UNDO_RETENTION
    with ctx.db.begin() as db:
        db.execute(delete(Investment).where(Investment.deleted_at <= limit))
        db.execute(delete(InvestmentLine).where(InvestmentLine.deleted_at <= limit))
        db.execute(delete(Loan).where(Loan.deleted_at <= limit))
