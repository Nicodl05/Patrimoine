"""Amortization, checked by hand. All amounts are fictitious."""

from datetime import date

import pytest

from foyer.domain.amortization import Terms, compute, history, instalment_date

# 1 000 € at 12 % (1 % a month) over 3 months: instalment 340.02 €.
#   interest 10.00, capital 330.02, left 669.98
#   interest  6.70, capital 333.32, left 336.66
#   interest  3.37, last instalment 340.03
SMALL = Terms(100_000, 1_200, date(2026, 1, 15), 3)


@pytest.mark.parametrize(
    ("day", "remaining", "interest_left"),
    [
        (date(2025, 6, 1), 100_000, 2_007),
        (date(2026, 1, 14), 100_000, 2_007),
        (date(2026, 1, 15), 66_998, 1_007),
        (date(2026, 2, 15), 33_666, 337),
        (date(2026, 3, 14), 33_666, 337),
        (date(2026, 3, 15), 0, 0),
        (date(2090, 1, 1), 0, 0),
    ],
)
def test_hand_checked_schedule(day: date, remaining: int, interest_left: int) -> None:
    result = compute(SMALL, day)
    assert result.monthly_payment_cents == 34_002
    assert result.remaining_cents == remaining
    assert result.repaid_cents == 100_000 - remaining
    assert result.interest_remaining_cents == interest_left
    assert result.end_date == date(2026, 3, 15)


def test_usual_mortgage_instalment() -> None:
    # 200 000 € at 3.45 % over 20 years: r = 0.002875, (1 + r)^240 = 1.991742,
    # instalment = 575 x 1.991742 / 0.991742 = 1 154.79 €.
    result = compute(Terms(20_000_000, 345, date(2026, 1, 5), 240), date(2026, 1, 5))
    assert result.monthly_payment_cents == 115_479
    # First month: 200 000 x 3.45 % / 12 = 575.00 of interest.
    assert result.remaining_cents == 20_000_000 - (115_479 - 57_500)


def test_zero_rate_last_instalment_absorbs_the_rounding() -> None:
    terms = Terms(1_000, 0, date(2026, 1, 1), 3)  # 3.33, 3.33, 3.34
    left = [compute(terms, date(2026, month, 1)).remaining_cents for month in (1, 2, 3)]
    assert left == [667, 334, 0]
    assert compute(terms, date(2026, 1, 1)).interest_remaining_cents == 0


@pytest.mark.parametrize(("principal", "months"), [(10, 480), (720, 480), (0, 12)])
def test_tiny_loans_never_go_negative(principal: int, months: int) -> None:
    terms = Terms(principal, 0, date(2026, 1, 1), months)
    points = history(terms, date(2025, 1, 1), date(2100, 1, 1))
    values = [value for _, value in points]
    assert values == sorted(values, reverse=True)
    assert min(values) >= 0
    assert values[-1] == 0


@pytest.mark.parametrize(
    ("start", "index", "expected"),
    [
        (date(2026, 1, 31), 1, date(2026, 2, 28)),
        (date(2028, 1, 31), 1, date(2028, 2, 29)),
        (date(2026, 1, 31), 2, date(2026, 3, 31)),
        (date(2026, 1, 31), 3, date(2026, 4, 30)),
        (date(2024, 2, 29), 12, date(2025, 2, 28)),
        (date(2026, 11, 30), 3, date(2027, 2, 28)),
    ],
)
def test_instalment_days(start: date, index: int, expected: date) -> None:
    assert instalment_date(start, index) == expected


def test_a_short_month_instalment_is_paid_on_its_last_day() -> None:
    terms = Terms(1_200, 0, date(2026, 1, 31), 12)
    assert compute(terms, date(2026, 2, 27)).remaining_cents == 1_100
    assert compute(terms, date(2026, 2, 28)).remaining_cents == 1_000
    assert history(terms, date(2026, 2, 1), date(2026, 3, 31)) == [
        (date(2026, 2, 1), 1_100),
        (date(2026, 2, 28), 1_000),
        (date(2026, 3, 31), 900),
    ]
