"""Net worth and monthly change. All amounts are fictitious."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from foyer.domain import holdings, net_worth
from foyer.domain.net_worth import Position
from tests.conftest import Browser, World

TODAY = date(2026, 3, 15)
LAST_MONTH = date(2026, 2, 27)


def position(
    number: int,
    wealth_class: net_worth.WealthClass,
    value: int,
    previous: int | None = None,
    owner: int | None = None,
) -> Position:
    history = [] if previous is None else [(LAST_MONTH, previous)]
    return Position(number, wealth_class, owner, value, [*history, (TODAY, value)])


def test_net_is_assets_minus_loans_and_may_be_negative() -> None:
    result = net_worth.summarise([position(1, "cash", 1_001), position(1, "loan", 5_000)], TODAY)
    assert (result.assets_cents, result.debt_cents, result.net_cents) == (1_001, 5_000, -3_999)
    assert result.debt_share_bp == 49_950
    assert result.classes[-1].wealth_class == "loan"
    first, second = result.members
    assert (first.net_cents, second.net_cents) == (501 - 2_500, 500 - 2_500)


def test_classes_are_listed_by_value_without_loans_when_there_are_none() -> None:
    result = net_worth.summarise([position(1, "pea", 100), position(2, "crypto", 300)], TODAY)
    assert [item.wealth_class for item in result.classes][:3] == ["crypto", "pea", "cash"]
    assert len(result.classes) == 8
    assert result.debt_share_bp == 0


def test_without_assets_there_is_no_share() -> None:
    result = net_worth.summarise([position(1, "loan", 100)], TODAY)
    assert result.debt_share_bp is None
    assert result.classes[-1].share_bp is None


def test_monthly_change_counts_repaid_capital_and_leaves_new_positions_out() -> None:
    result = net_worth.summarise(
        [
            position(1, "pea", 1_500, previous=1_000),
            position(2, "pea", 700),
            position(3, "cto", 900, previous=0),
            position(4, "scpi", 0),
            position(1, "loan", 8_000, previous=8_400),
        ],
        TODAY,
    )
    changes = {item.wealth_class: item.change_cents for item in result.classes}
    assert (changes["pea"], changes["cto"], changes["loan"], changes["scpi"]) == (
        500,
        None,
        400,
        None,
    )
    assert (result.change_cents, result.new_count) == (900, 2)
    assert result.comparable_from == "2026-03"


def test_no_history_gives_no_change() -> None:
    result = net_worth.summarise([position(1, "pea", 1)], TODAY)
    assert result.change_cents is None
    assert net_worth.summarise([], TODAY).comparable_from is None


def test_comparable_from_rolls_over_the_year() -> None:
    item = Position(1, "pea", None, 5, [(date(2026, 12, 3), 5)])
    assert net_worth.summarise([item], date(2026, 12, 3)).comparable_from == "2027-01"


@pytest.mark.parametrize(
    ("quantity", "price", "cents"),
    [("0.5", "0.01", 1), ("0.4999", "0.01", 0), ("999999999.99999999", "1", 100_000_000_000)],
)
def test_line_value_rounds_half_up(quantity: str, price: str, cents: int) -> None:
    assert holdings.amount_cents(Decimal(quantity), Decimal(price)) == cents


@pytest.mark.parametrize(("gain", "cost", "bp"), [(1, 3, 3_333), (-1, 3, -3_333), (5, 0, None)])
def test_gain_in_basis_points(gain: int, cost: int, bp: int | None) -> None:
    assert holdings.gain_bp(gain, cost) == bp


@pytest.mark.parametrize(
    ("code", "valid"),
    [("US0378331005", True), ("ZZ0000000016", True), ("ZZ0000000017", False), ("abc", False)],
)
def test_isin_check_digit(code: str, valid: bool) -> None:
    assert holdings.isin_is_valid(code) is valid


def test_plain_has_no_exponent_nor_trailing_zero() -> None:
    assert [holdings.plain(Decimal(t)) for t in ("1E+3", "2.500", "0.00")] == ["1000", "2.5", "0"]


def test_a_base_of_zero_is_new() -> None:
    result = net_worth.summarise([position(1, "pea", 900, previous=0)], TODAY)
    (item,) = next(group for group in result.classes if group.positions).positions
    assert (item.is_new, item.change_cents, result.change_cents) == (True, None, None)


def test_month_starts_at_paris_midnight(browser: Browser, world: World) -> None:
    # 23:30 on 31 March in Paris, then 00:30 on 1 April while UTC is still in March.
    world.clock.now = datetime(2026, 3, 31, 21, 30, tzinfo=UTC)
    assert browser.login().status_code == 200
    body = {"name": "PEA fictif", "type": "pea", "value_cents": 1_000}
    item = browser.post("/api/investments", body).json()["id"]
    world.clock.advance(hours=1)
    changed = browser.patch(f"/api/investments/{item}", {"value_cents": 1_500}).json()
    wealth = changed["portfolio"]["wealth"]
    assert (wealth["change_cents"], wealth["new_count"]) == (500, 0)
