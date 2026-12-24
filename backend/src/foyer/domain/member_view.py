"""What each member owns of a common amount. Pure functions on integer cents.

A share is given in basis points of the first member; the second one has the exact
complement, so both parts always add up to the amount. Rounding item by item must still
add up to the share of the total, so the odd cents are carried from one item to the next.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict

from foyer.domain.budget import FULL_BP

HALF_BP = FULL_BP // 2


class Share(TypedDict):
    """What one member owns of an investment or bears of a loan."""

    member_id: int
    share_bp: int


@dataclass(frozen=True)
class Part:
    """The part of the first member in one item."""

    cents: int
    up: bool  # rounding direction, to apply to the other figures of the same item


def first_part(value: int, first_bp: int, up: bool) -> int:
    return (value * first_bp + (FULL_BP - 1 if up else 0)) // FULL_BP


def first_parts(items: Sequence[tuple[int, int]], round_up: bool = True) -> list[Part]:
    """Parts of the first member in (value, first_bp) items.

    They add up to the exact share of the total, rounded up (or down without `round_up`).
    """
    result = []
    exact_total = 0
    for value, bp in items:
        before = first_part(exact_total, 1, round_up)
        carried = exact_total % FULL_BP != 0
        exact_total += value * bp
        cents = first_part(exact_total, 1, round_up) - before
        exact = cents * FULL_BP == value * bp
        # An exact part takes the direction that the carry gives to the next one.
        up = carried != round_up if exact else cents * FULL_BP > value * bp
        result.append(Part(cents, up))
    return result
