"""Bounds and vocabulary of the loans."""

from datetime import date
from typing import Literal

BalanceMode = Literal["auto", "manual"]
MAX_RATE_BP = 10_000
# Accepted dates of a purchase or of a first instalment.
FIRST_DAY = date(1900, 1, 1)
LAST_DAY = date(2100, 12, 31)
