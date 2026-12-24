"""Valuation of holding lines. Pure functions on Decimal and integer cents: no float, no I/O."""

import re
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Literal

from foyer.domain.budget import share_bp

LineKind = Literal["security", "cash"]
PriceSource = Literal["manual", "csv"]

QUANTITY_PLACES = 8
PRICE_PLACES = 6
# Integer digits of a quantity or of a unit price.
MAX_DIGITS = 9

_ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")


def amount_cents(quantity: Decimal, price: Decimal) -> int:
    """Cents of `quantity` units at `price` euros each, rounded half up."""
    with localcontext(prec=50):  # the product of two bounded values is exact
        return int((quantity * price * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def gain_bp(gain_cents: int, cost_cents: int) -> int | None:
    """Signed gain over the cost in basis points; None without a cost."""
    if cost_cents <= 0:
        return None
    share = share_bp(abs(gain_cents), cost_cents)
    return -share if gain_cents < 0 else share


def plain(value: Decimal) -> str:
    """Canonical text of a decimal: no exponent, no trailing zeros."""
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def stored_decimal(text: str | None, places: int) -> Decimal | None:
    """A quantity or price as stored; None when absent or not a bounded plain decimal."""
    pattern = rf"[0-9]{{1,{MAX_DIGITS}}}(\.[0-9]{{0,{places}}})?"
    if not isinstance(text, str) or not re.fullmatch(pattern, text):
        return None
    return Decimal(text)


def isin_is_valid(code: str) -> bool:
    """Format and check digit (Luhn over the letters expanded to numbers)."""
    if not _ISIN.fullmatch(code):
        return False
    digits = "".join(str(int(char, 36)) for char in code)
    total = 0
    for index, char in enumerate(reversed(digits)):
        number = int(char) * (2 if index % 2 else 1)
        total += number // 10 + number % 10
    return total % 10 == 0
