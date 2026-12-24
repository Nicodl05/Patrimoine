"""Fixed-rate loans repaid by constant monthly instalments. Pure functions, integer cents.

The annual nominal rate is in basis points and the monthly rate is a twelfth of it.
The instalment and the interest of each month are rounded half up to the cent; the
last instalment absorbs what rounding left. Borrower insurance is not included.

Instalment `n` falls `n` months after the first one, on the same day, or on the last
day of a shorter month. It counts as paid on its day.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext

from foyer.domain.budget import FULL_BP

MAX_MONTHS = 480
# The monthly rate is rate_bp / _RATE_DIVISOR.
_RATE_DIVISOR = 12 * FULL_BP
_PRECISION = 50


@dataclass(frozen=True)
class Terms:
    principal_cents: int
    rate_bp: int
    start_date: date  # first instalment
    duration_months: int  # 1..MAX_MONTHS


@dataclass(frozen=True)
class Computed:
    monthly_payment_cents: int
    remaining_cents: int
    repaid_cents: int
    interest_remaining_cents: int
    end_date: date  # last instalment


def _rounded(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def instalment_date(start: date, index: int) -> date:
    """Day of the instalment `index`, 0 being the first one."""
    year, month = divmod(start.year * 12 + start.month - 1 + index, 12)
    return date(year, month + 1, min(start.day, monthrange(year, month + 1)[1]))


def monthly_payment_cents(terms: Terms) -> int:
    """The constant instalment."""
    with localcontext(prec=_PRECISION):
        principal = Decimal(terms.principal_cents)
        if terms.rate_bp == 0:
            return _rounded(principal / terms.duration_months)
        rate = Decimal(terms.rate_bp) / _RATE_DIVISOR
        return _rounded(principal * rate / (1 - (1 + rate) ** -terms.duration_months))


def _schedule(terms: Terms) -> list[tuple[int, int]]:
    """(interest, capital left) after each instalment."""
    payment = monthly_payment_cents(terms)
    balance = terms.principal_cents
    rows = []
    for index in range(terms.duration_months):
        # Exact integer half-up rounding of balance * rate_bp / _RATE_DIVISOR.
        interest = (2 * balance * terms.rate_bp + _RATE_DIVISOR) // (2 * _RATE_DIVISOR)
        if index == terms.duration_months - 1:
            balance = 0
        else:
            # On a tiny loan the rounded instalment may repay everything early.
            balance -= min(balance, payment - interest)
        rows.append((interest, balance))
    return rows


def _paid(terms: Terms, day: date) -> int:
    """Number of instalments paid on `day`."""
    start = terms.start_date
    months = (day.year - start.year) * 12 + day.month - start.month
    if 0 <= months < terms.duration_months and instalment_date(start, months) > day:
        return months
    return max(0, min(months + 1, terms.duration_months))


def compute(terms: Terms, day: date) -> Computed:
    """Where the loan stands on `day`."""
    rows = _schedule(terms)
    paid = _paid(terms, day)
    remaining = rows[paid - 1][1] if paid else terms.principal_cents
    return Computed(
        monthly_payment_cents=monthly_payment_cents(terms),
        remaining_cents=remaining,
        repaid_cents=terms.principal_cents - remaining,
        interest_remaining_cents=sum(interest for interest, _ in rows[paid:]),
        end_date=instalment_date(terms.start_date, terms.duration_months - 1),
    )


def history(terms: Terms, since: date, until: date) -> list[tuple[date, int]]:
    """Capital left on `since`, then on each instalment day up to `until`."""
    rows = _schedule(terms)
    paid = _paid(terms, since)
    points = [(since, rows[paid - 1][1] if paid else terms.principal_cents)]
    for index in range(paid, _paid(terms, until)):
        points.append((instalment_date(terms.start_date, index), rows[index][1]))
    return points
