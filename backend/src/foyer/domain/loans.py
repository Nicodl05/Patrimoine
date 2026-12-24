"""Bounds and vocabulary of the loans."""

import re
from datetime import date
from typing import Literal

BalanceMode = Literal["auto", "manual"]
MAX_RATE_BP = 10_000
# Accepted dates of a purchase or of a first instalment.
FIRST_DAY = date(1900, 1, 1)
LAST_DAY = date(2100, 12, 31)
# Words of a folded label (lower case, no accent) naming a repayment.
_REPAYMENT = re.compile(r"\b(pret|credit|emprunt)s?\b")


def is_repayment_label(folded: str) -> bool:
    """Whether a line of the housing box repays a loan, its insurance excluded."""
    return "assurance" not in folded and _REPAYMENT.search(folded) is not None
