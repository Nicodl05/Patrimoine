"""Net worth rules. Pure functions on integer cents: no float, no I/O.

Net worth is assets minus the remaining capital of the loans; it may be negative.

The monthly change is the current value minus the last one known before the first day
of the current month. It includes contributions: it is not a performance. A position
without such a value, or whose base is 0, is new and left out. For a loan the change
is the capital repaid, so that positive always means a higher net worth.

A soft-deleted position is not given here at all: it leaves both the current value and
the base, so net worth drops without the monthly change showing it (and undoing the
deletion brings both back). A deleted line of a remaining investment does count, as a
lower value. See ADR 0006.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal

from foyer.domain.budget import FULL_BP, share_bp
from foyer.domain.investments import History, InvestmentType
from foyer.domain.member_view import HALF_BP, first_parts

WealthClass = Literal[
    "cash", "pea", "cto", "scpi", "real_estate", "crypto", "assurance_vie", "other", "loan"
]
# Order between classes of equal value; loans always come last.
ASSET_WEALTH_CLASSES: tuple[WealthClass, ...] = (
    "cash",
    "pea",
    "cto",
    "scpi",
    "real_estate",
    "crypto",
    "assurance_vie",
    "other",
)
_CLASS_OF_TYPE: dict[InvestmentType, WealthClass] = {
    "livret_a": "cash",
    "ldds": "cash",
    "livret_jeune": "cash",
    "livret": "cash",
    "pea": "pea",
    "cto": "cto",
    "scpi": "scpi",
    "real_estate": "real_estate",
    "crypto": "crypto",
    "assurance_vie": "assurance_vie",
    "other": "other",
}


def class_of(kind: InvestmentType) -> WealthClass:
    return _CLASS_OF_TYPE[kind]


@dataclass(frozen=True)
class Position:
    """An investment, or a loan (class "loan", value = remaining capital)."""

    id: int
    wealth_class: WealthClass
    owner: int | None  # 0 or 1 for a personal one, None for a common one
    value_cents: int
    history: History
    purchase_price_cents: int | None = None  # properties only
    first_bp: int = HALF_BP  # share of the first member in a common position


@dataclass(frozen=True)
class PositionSummary:
    id: int
    value_cents: int
    share_bp: int | None  # share of the assets; None without assets
    change_cents: int | None
    is_new: bool  # holds something but has nothing to compare with


@dataclass(frozen=True)
class ClassSummary:
    wealth_class: WealthClass
    value_cents: int
    share_bp: int | None
    change_cents: int | None
    new_count: int
    positions: list[PositionSummary]


@dataclass(frozen=True)
class MemberWorth:
    assets_cents: int
    debt_cents: int
    net_cents: int


@dataclass(frozen=True)
class RealEstate:
    """The properties, and what is left of them once every loan is deducted."""

    value_cents: int
    debt_cents: int
    equity_cents: int  # value minus debt, may be negative
    purchase_price_cents: int | None  # None unless known for every property with a value


@dataclass(frozen=True)
class Wealth:
    assets_cents: int
    debt_cents: int
    net_cents: int
    debt_share_bp: int | None  # may exceed 10000
    change_cents: int | None
    new_count: int
    comparable_from: str | None  # first month (YYYY-MM) with something to compare with
    classes: list[ClassSummary]  # every asset class by value, then the loans if any
    members: tuple[MemberWorth, MemberWorth]
    real_estate: RealEstate


def _previous(history: History, today: date) -> int | None:
    start = today.replace(day=1)
    known = [value for day, value in history if day < start]
    return known[-1] if known and known[-1] else None


def _summary(position: Position, assets: int, today: date) -> PositionSummary:
    previous = _previous(position.history, today)
    change = None
    if previous is not None:
        change = position.value_cents - previous
        if position.wealth_class == "loan":
            change = -change
    return PositionSummary(
        id=position.id,
        value_cents=position.value_cents,
        share_bp=share_bp(position.value_cents, assets) if assets else None,
        change_cents=change,
        is_new=change is None and position.value_cents != 0,
    )


def _total_change(items: Sequence[PositionSummary]) -> int | None:
    changes = [item.change_cents for item in items if item.change_cents is not None]
    return sum(changes) if changes else None


def _class_summary(
    wealth_class: WealthClass, positions: Sequence[Position], assets: int, today: date
) -> ClassSummary:
    items = [
        _summary(item, assets, today) for item in positions if item.wealth_class == wealth_class
    ]
    items.sort(key=lambda item: -item.value_cents)
    value = sum(item.value_cents for item in items)
    return ClassSummary(
        wealth_class=wealth_class,
        value_cents=value,
        share_bp=share_bp(value, assets) if assets else None,
        change_cents=_total_change(items),
        new_count=sum(item.is_new for item in items),
        positions=items,
    )


def _comparable_from(positions: Sequence[Position]) -> str | None:
    firsts = [day for item in positions for day, value in item.history if value]
    if not firsts:
        return None
    first = min(firsts)
    year, month = divmod(first.year * 12 + first.month, 12)
    return f"{year:04d}-{month + 1:02d}"


def _real_estate(positions: Sequence[Position], debt: int) -> RealEstate:
    owned = [item for item in positions if item.wealth_class == "real_estate"]
    value = sum(item.value_cents for item in owned)
    prices = [item.purchase_price_cents for item in owned if item.purchase_price_cents is not None]
    unknown = any(item.purchase_price_cents is None and item.value_cents for item in owned)
    price = sum(prices) if prices and not unknown else None
    return RealEstate(value, debt, value - debt, price)


def summarise(positions: Sequence[Position], today: date) -> Wealth:
    """Everything the wealth view displays; common ones follow their shares."""
    loans = [item for item in positions if item.wealth_class == "loan"]
    assets = sum(item.value_cents for item in positions if item.wealth_class != "loan")
    debt = sum(item.value_cents for item in loans)
    classes = [_class_summary(key, positions, assets, today) for key in ASSET_WEALTH_CLASSES]
    classes.sort(key=lambda item: -item.value_cents)
    if loans:
        classes.append(_class_summary("loan", positions, assets, today))
    items = [item for group in classes for item in group.positions]

    def shares(of_loans: bool) -> tuple[int, int]:
        chosen = [item for item in positions if (item.wealth_class == "loan") == of_loans]
        parts = first_parts(
            [
                (
                    item.value_cents,
                    item.first_bp if item.owner is None else (FULL_BP if item.owner == 0 else 0),
                )
                for item in chosen
            ]
        )
        first = sum(part.cents for part in parts)
        return first, sum(item.value_cents for item in chosen) - first

    owned, owed = shares(False), shares(True)
    first_member, second_member = (
        MemberWorth(owned[index], owed[index], owned[index] - owed[index]) for index in (0, 1)
    )
    return Wealth(
        assets_cents=assets,
        debt_cents=debt,
        net_cents=assets - debt,
        debt_share_bp=share_bp(debt, assets) if assets else None,
        change_cents=_total_change(items),
        new_count=sum(item.is_new for item in items),
        comparable_from=_comparable_from(positions),
        classes=classes,
        members=(first_member, second_member),
        real_estate=_real_estate(positions, debt),
    )
