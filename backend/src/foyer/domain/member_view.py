"""What one member bears of common amounts, at 50/50. Pure functions on integer cents.

Halving item by item must still add up to the half of the total, so the odd cents go
alternately up and down. Both members' halves then add up to each item exactly.
"""

from collections.abc import Sequence


def round_ups(values: Sequence[int], first_up: bool) -> list[bool]:
    """Which halves are rounded up: the odd values alternate, starting with `first_up`."""
    result = []
    up = first_up
    for value in values:
        result.append(up)
        if value % 2:
            up = not up
    return result


def half(value: int, up: bool) -> int:
    return (value + up) // 2
