"""Budget rules (spec 5). Pure functions on integer cents: no float, no I/O.

Pairs are always ordered (first member, second member); the first member is the one who
receives the remaining cent of an uneven split.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

Frequency = Literal["monthly", "quarterly", "annual"]
SplitMode = Literal["equal", "income", "fixed", "percent"]
BoxKind = Literal["income", "tax", "housing", "saving"]
Status = Literal["green", "orange", "red"]
RemainderLevel = Literal["negative", "low", "ok"]

Pair = tuple[int, int]

FULL_BP = 10_000

MONTHS: dict[Frequency, int] = {"monthly": 1, "quarterly": 3, "annual": 12}
# Box kinds that count as spending; None is an ordinary box.
SPENDING_KINDS: frozenset[BoxKind | None] = frozenset({None, "housing"})
# Orange under 1/20 (5 %) of the income.
_LOW_REMAINDER_DIVISOR = 20
# A remainder under this amount (150 euros) is "low", whatever the income.
LOW_REMAINDER_CENTS = 15_000


def nature(kind: BoxKind | None) -> str:
    """What the lines of a box are; a line never changes nature by moving."""
    return "spending" if kind in SPENDING_KINDS else str(kind)


class SplitError(ValueError):
    """Shares do not add up to the line. The message is shown in French."""


@dataclass(frozen=True)
class Line:
    """What the rules need to know about a budget line."""

    id: int
    box_id: int
    kind: BoxKind | None
    name: str
    amount_cents: int
    frequency: Frequency
    owner: int | None  # 0 or 1 for a personal line, None for a common one
    split_mode: SplitMode = "equal"
    fixed: Pair | None = None
    counts_in_split: bool = True
    percent: Pair | None = None  # basis points


@dataclass(frozen=True)
class Totals:
    """Monthly figures of a member, or of the household."""

    income_cents: int
    taxes_cents: int
    personal_spending_cents: int
    common_spending_cents: int
    spending_cents: int
    savings_cents: int
    remainder_cents: int
    status: Status
    remainder_level: RemainderLevel


@dataclass(frozen=True)
class BoxInfo:
    id: int
    name: str
    icon: str
    color: str


@dataclass(frozen=True)
class Slice:
    box_id: int
    box_ids: tuple[int, ...]
    name: str
    icon: str | None
    color: str | None
    amount_cents: int
    share_bp: int


def monthly_cents(amount_cents: int, frequency: Frequency) -> int:
    """Monthly equivalent of a non-negative amount, rounded half up to the cent."""
    months = MONTHS[frequency]
    return (2 * amount_cents + months) // (2 * months)


def format_euros(cents: int) -> str:
    """French format of a non-negative amount: 1 234,56 €."""
    euros, rest = divmod(cents, 100)
    grouped = f"{euros:,}".replace(",", "\u202f")
    return f"{grouped},{rest:02d}\u00a0€"


def split(
    total_cents: int,
    mode: SplitMode,
    incomes: Pair = (0, 0),
    fixed: Pair | None = None,
    percent: Pair | None = None,
) -> Pair:
    """Share a monthly amount; the two shares always sum to the total.

    Raises:
        SplitError: fixed or percent shares missing, negative or not adding up to the
            total (10000 basis points for percentages).
    """
    if mode == "fixed":
        if fixed is None:
            raise SplitError("Indiquez le montant fixe de chaque membre")
        if min(fixed) < 0:
            raise SplitError("Les montants fixes ne peuvent pas être négatifs")
        if sum(fixed) != total_cents:
            raise SplitError(
                f"La somme des montants fixes ({format_euros(sum(fixed))}) doit être égale "
                f"au montant mensuel ({format_euros(total_cents)})"
            )
        return fixed
    if mode == "percent":
        if percent is None:
            raise SplitError("Indiquez le pourcentage de chaque membre")
        if min(percent) < 0 or sum(percent) != FULL_BP:
            raise SplitError("La somme des pourcentages doit être égale à 100 %")
        weights = percent
    else:
        weights = incomes if mode == "income" and sum(incomes) > 0 else (1, 1)
    # Flooring the second share gives the remaining cent to the first member.
    second = total_cents * weights[1] // sum(weights)
    return total_cents - second, second


def split_basis(lines: Iterable[Line]) -> Pair:
    """Monthly pre-tax income of each member used by the "by income" split."""
    basis = [0, 0]
    for line in lines:
        if line.kind == "income" and line.owner is not None and line.counts_in_split:
            basis[line.owner] += monthly_cents(line.amount_cents, line.frequency)
    return basis[0], basis[1]


def line_shares(line: Line, incomes: Pair) -> Pair:
    """Who bears the monthly value of a line."""
    total = monthly_cents(line.amount_cents, line.frequency)
    if line.owner is not None:
        return (total, 0) if line.owner == 0 else (0, total)
    return split(total, line.split_mode, incomes, line.fixed, line.percent)


def first_member_bp(line: Line, incomes: Pair) -> int | None:
    """Share of the first member in a line, in basis points; None when it says nothing.

    A common line at 0 only says something with percentages.
    """
    if line.owner is not None:
        return FULL_BP if line.owner == 0 else 0
    if line.split_mode == "percent":
        return None if line.percent is None else line.percent[0]
    if not line.amount_cents:
        return None
    if line.split_mode == "fixed":
        return None if line.fixed is None else share_bp(line.fixed[0], sum(line.fixed))
    if line.split_mode == "income" and sum(incomes) > 0:
        return share_bp(incomes[0], sum(incomes))
    return FULL_BP // 2


def sum_shares(lines: Iterable[Line], incomes: Pair) -> Pair:
    """Monthly amount borne by each member for these lines; adds up to their monthly total.

    `incomes` is the household split basis, not that of the lines given.
    """
    first = second = 0
    for line in lines:
        shares = line_shares(line, incomes)
        first, second = first + shares[0], second + shares[1]
    return first, second


def status(remainder_cents: int, income_cents: int) -> Status:
    if remainder_cents < 0:
        return "red"
    if remainder_cents * _LOW_REMAINDER_DIVISOR < income_cents:
        return "orange"
    return "green"


def remainder_level(remainder_cents: int) -> RemainderLevel:
    """Level of what is left once all income has paid taxes, spending and savings."""
    if remainder_cents < 0:
        return "negative"
    if remainder_cents < LOW_REMAINDER_CENTS:
        return "low"
    return "ok"


def _totals(income: int, taxes: int, personal: int, common: int, savings: int) -> Totals:
    remainder = income - taxes - personal - common - savings
    return Totals(
        income_cents=income,
        taxes_cents=taxes,
        personal_spending_cents=personal,
        common_spending_cents=common,
        spending_cents=personal + common,
        savings_cents=savings,
        remainder_cents=remainder,
        status=status(remainder, income),
        remainder_level=remainder_level(remainder),
    )


def _sums(lines: Sequence[Line], incomes: Pair) -> list[dict[str, int]]:
    keys = ("income", "tax", "personal", "common", "saving")
    sums = [dict.fromkeys(keys, 0), dict.fromkeys(keys, 0)]
    for line in lines:
        if line.kind in SPENDING_KINDS:
            key = "common" if line.owner is None else "personal"
        else:
            key = str(line.kind)
        for member, share in enumerate(line_shares(line, incomes)):
            sums[member][key] += share
    return sums


def member_totals(lines: Sequence[Line], incomes: Pair, member: int) -> Totals:
    """Figures of one member; `incomes` is the household split basis."""
    s = _sums(lines, incomes)[member]
    return _totals(s["income"], s["tax"], s["personal"], s["common"], s["saving"])


def totals(lines: Sequence[Line]) -> tuple[tuple[Totals, Totals], Totals]:
    """Per member and household figures; the household is the sum of both members."""
    incomes = split_basis(lines)
    first, second = (member_totals(lines, incomes, member) for member in (0, 1))
    household = _totals(
        first.income_cents + second.income_cents,
        first.taxes_cents + second.taxes_cents,
        first.personal_spending_cents + second.personal_spending_cents,
        first.common_spending_cents + second.common_spending_cents,
        first.savings_cents + second.savings_cents,
    )
    return (first, second), household


def share_bp(part_cents: int, whole_cents: int) -> int:
    """Share in basis points (10000 = 100 %), rounded half up."""
    if whole_cents <= 0:
        return 0
    return (2 * part_cents * 10_000 + whole_cents) // (2 * whole_cents)


def _shares_bp(amounts: Sequence[int]) -> list[int]:
    """Shares in basis points that add up to exactly 10000 (largest remainder).

    Equal remainders are served in the order given. `amounts` are all positive.
    """
    total = sum(amounts)
    parts = [divmod(amount * FULL_BP, total) for amount in amounts]
    shares = [quotient for quotient, _ in parts]
    by_remainder = sorted(range(len(parts)), key=lambda index: -parts[index][1])
    for index in by_remainder[: FULL_BP - sum(shares)]:
        shares[index] += 1
    return shares


def pie(boxes: Sequence[BoxInfo], amounts: dict[int, int]) -> tuple[int, list[Slice]]:
    """Total and one slice per box, largest first.

    `boxes` gives the order used between equal amounts. Empty boxes have no slice.
    """
    ranked = sorted(
        (box for box in boxes if amounts.get(box.id, 0) > 0),
        key=lambda box: -amounts[box.id],
    )
    shares = _shares_bp([amounts[box.id] for box in ranked])
    slices = [
        Slice(
            box_id=box.id,
            box_ids=(box.id,),
            name=box.name,
            icon=box.icon,
            color=box.color,
            amount_cents=amounts[box.id],
            share_bp=share,
        )
        for box, share in zip(ranked, shares, strict=True)
    ]
    return sum(item.amount_cents for item in slices), slices
