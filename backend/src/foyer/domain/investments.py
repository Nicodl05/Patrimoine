"""Investment rules. Pure functions on integer cents: no float, no I/O.

Values are entered by hand. Pairs are ordered (first member, second member).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Literal, get_args

from foyer.domain.budget import share_bp, split

InvestmentType = Literal[
    "pea", "livret", "assurance_vie", "cto", "scpi", "crypto", "real_estate", "other"
]
# Display order of the breakdown by type.
TYPES: tuple[InvestmentType, ...] = get_args(InvestmentType)

# Optional allocations of an investment, typed by hand, in basis points.
Zone = Literal["france", "europe_ex_france", "usa", "asia_pacific", "emerging", "other"]
AssetClass = Literal["equity", "real_estate", "bonds", "euro_fund", "cash", "other"]
ZONES: tuple[Zone, ...] = get_args(Zone)
ASSET_CLASSES: tuple[AssetClass, ...] = get_args(AssetClass)
# Bucket of whatever is not allocated; it comes last in the breakdowns.
Unassigned = Literal["unassigned"]
UNASSIGNED: Unassigned = "unassigned"
FULL_BP = 10_000

History = Sequence[tuple[date, int]]  # (day, value in cents), oldest first


@dataclass(frozen=True)
class Holding:
    """What the rules need to know about an investment."""

    type: InvestmentType
    owner: int | None  # 0 or 1 for a personal one, None for a common one
    value_cents: int
    monthly_contribution_cents: int
    zones: Mapping[Zone, int] = field(default_factory=dict)
    asset_classes: Mapping[AssetClass, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Slice[K: str]:
    key: K
    value_cents: int
    share_bp: int


@dataclass(frozen=True)
class Exposure:
    """Allocation of a total; only non-empty buckets, which add up to it exactly."""

    by_zone: list[Slice[Zone | Unassigned]]
    by_asset_class: list[Slice[AssetClass | Unassigned]]


@dataclass(frozen=True)
class Amounts:
    value_cents: int
    monthly_contribution_cents: int
    share_bp: int  # share of the total value


@dataclass(frozen=True)
class Breakdown:
    total: Amounts
    by_type: list[tuple[InvestmentType, Amounts]]  # types in use only
    by_owner: tuple[Amounts, Amounts, Amounts]  # first, second, common
    members: tuple[Amounts, Amounts]  # own plus half of the common ones
    exposure: Exposure
    member_exposure: tuple[Exposure, Exposure]


@dataclass(frozen=True)
class MonthTotal:
    month: str  # YYYY-MM
    total_cents: int


def _sum(holdings: Sequence[Holding], total_value: int) -> Amounts:
    value = sum(item.value_cents for item in holdings)
    return Amounts(
        value,
        sum(item.monthly_contribution_cents for item in holdings),
        share_bp(value, total_value),
    )


def apportion(total: int, weights: Sequence[int]) -> list[int]:
    """Split `total` in proportion to `weights` by largest remainder; ties go first."""
    whole = sum(weights)
    if not whole:
        return [0] * len(weights)
    parts = [total * weight // whole for weight in weights]
    by_remainder = sorted(range(len(weights)), key=lambda i: -(total * weights[i] % whole))
    for index in by_remainder[: total - sum(parts)]:
        parts[index] += 1
    return parts


def _slices[K: str](
    total: int, weighted: Sequence[tuple[int, Mapping[K, int]]], keys: tuple[K, ...]
) -> list[Slice[K | Unassigned]]:
    """Share `total` between the buckets of (value, allocation) pairs."""
    weights = [
        sum(value * allocation.get(key, 0) for value, allocation in weighted) for key in keys
    ]
    weights.append(sum(value for value, _ in weighted) * FULL_BP - sum(weights))
    buckets: tuple[K | Unassigned, ...] = (*keys, UNASSIGNED)
    return [
        Slice(key, value, share_bp(value, total))
        for key, value in zip(buckets, apportion(total, weights), strict=True)
        if value
    ]


def _exposure(total: int, weighted: Sequence[tuple[int, Holding]]) -> Exposure:
    return Exposure(
        _slices(total, [(value, item.zones) for value, item in weighted], ZONES),
        _slices(total, [(value, item.asset_classes) for value, item in weighted], ASSET_CLASSES),
    )


def breakdown(holdings: Sequence[Holding]) -> Breakdown:
    """Totals by type, by owner and per member.

    The common total is halved once, so the members always add up to the total and the
    first one receives the remaining cent.
    """
    total_value = sum(item.value_cents for item in holdings)
    first, second, common = (
        _sum([item for item in holdings if item.owner == owner], total_value)
        for owner in (0, 1, None)
    )
    values = split(common.value_cents, "equal")
    monthly = split(common.monthly_contribution_cents, "equal")
    member_first, member_second = (
        Amounts(
            own.value_cents + values[index],
            own.monthly_contribution_cents + monthly[index],
            share_bp(own.value_cents + values[index], total_value),
        )
        for index, own in enumerate((first, second))
    )
    by_type = []
    for kind in TYPES:
        matching = [item for item in holdings if item.type == kind]
        if matching:
            by_type.append((kind, _sum(matching, total_value)))
    # Weights are doubled so that a common holding counts for exactly half.
    first_exposure, second_exposure = (
        _exposure(
            member.value_cents,
            [
                (item.value_cents * (2 if item.owner == index else 1), item)
                for item in holdings
                if item.owner in (index, None)
            ],
        )
        for index, member in enumerate((member_first, member_second))
    )
    return Breakdown(
        total=_sum(holdings, total_value),
        by_type=by_type,
        by_owner=(first, second, common),
        members=(member_first, member_second),
        exposure=_exposure(total_value, [(item.value_cents, item) for item in holdings]),
        member_exposure=(first_exposure, second_exposure),
    )


def monthly_series(histories: Sequence[History], today: date) -> list[MonthTotal]:
    """Total at the end of each month, from the first snapshot to the current month.

    The last known value of each investment is carried forward; before its first
    snapshot an investment counts for nothing.
    """
    starts = [history[0][0] for history in histories if history]
    if not starts:
        return []
    first = min(starts)
    series = []
    # Months are counted from year 0 to step over year boundaries.
    for index in range(first.year * 12 + first.month - 1, today.year * 12 + today.month):
        year, month = divmod(index, 12)
        key = (year, month + 1)
        total = 0
        for history in histories:
            known = [value for day, value in history if (day.year, day.month) <= key]
            total += known[-1] if known else 0
        series.append(MonthTotal(f"{year:04d}-{month + 1:02d}", total))
    return series
