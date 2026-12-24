"""Loans and the budget line that repays them. All data is fictitious."""

from typing import Any

import pytest

from foyer.domain.loans import is_repayment_label
from foyer.services import budget
from foyer.services.context import AppContext
from tests.budget.test_api import ALEX, SAM, tab
from tests.budget.test_split_and_views import portfolio
from tests.conftest import Browser, World

__all__ = ["tab"]


def add(tab: Browser, path: str, **body: Any) -> int:
    response = tab.post(path, body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def patch(tab: Browser, path: str, **body: Any) -> None:
    response = tab.patch(path, body)
    assert response.status_code == 200, response.text


def snapshot(tab: Browser) -> dict[str, Any]:
    return tab.get("/api/budget").json()


def box_id(tab: Browser, kind: str) -> int:
    return next(box["id"] for box in snapshot(tab)["boxes"] if box["special_kind"] == kind)


def default_line(tab: Browser) -> int:
    """The "Prêt immobilier" line of a new household, at 0; added on first use."""
    for box in snapshot(tab)["boxes"]:
        for line in box["lines"]:
            if line["name"] == "Prêt immobilier":
                return line["id"]
    return add(
        tab,
        "/api/lines",
        box_id=box_id(tab, "housing"),
        name="Prêt immobilier",
        amount_cents=0,
    )


def loan(tab: Browser, member: int | None = None) -> dict[str, Any]:
    return portfolio(tab, member)["loans"][0]


def bps(item: dict[str, Any]) -> list[int]:
    return [share["share_bp"] for share in item["effective_ownership"]]


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("pret immobilier", True),
        ("credit auto", True),
        ("emprunt", True),
        ("assurance pret immobilier", False),
        ("charges", False),
        ("pretzels", False),
    ],
)
def test_repayment_label(label: str, expected: bool) -> None:
    assert is_repayment_label(label) is expected


def test_the_only_repayment_line_is_linked_automatically(tab: Browser) -> None:
    line = default_line(tab)
    add(tab, "/api/loans", name="Prêt", remaining_cents=100_001)
    item = loan(tab)
    assert item["repayment_line_id"] is None
    assert item["repayment"] == {
        "line_id": line,
        "label": "Prêt immobilier",
        "monthly_cents": 0,
        "automatic": True,
    }
    options = portfolio(tab)["repayment_line_options"]
    assert {"line_id": line, "label": "Prêt immobilier", "box_name": "Logement"} in options


def _split(key: str, alex: int, sam: int) -> list[dict[str, int]]:
    return [{"member_id": ALEX, key: alex}, {"member_id": SAM, key: sam}]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (
            {"split_mode": "percent", "percent_shares": _split("share_bp", 7_000, 3_000)},
            [7_000, 3_000],
        ),
        (
            {"split_mode": "fixed", "fixed_shares": _split("amount_cents", 60_000, 30_000)},
            [6_667, 3_333],
        ),
        ({"split_mode": "equal", "amount_cents": 90_000}, [5_000, 5_000]),
        ({"split_mode": "income", "amount_cents": 90_000}, [7_500, 2_500]),
        ({"owner_id": SAM, "amount_cents": 90_000}, [0, 10_000]),
    ],
)
def test_debt_follows_the_split_of_the_line(
    tab: Browser, line: dict[str, Any], expected: list[int]
) -> None:
    boxes = {box["special_kind"]: box["id"] for box in snapshot(tab)["boxes"]}
    for owner, cents in ((ALEX, 300_000), (SAM, 100_000)):
        add(
            tab,
            "/api/lines",
            box_id=boxes["income"],
            name="Paie",
            amount_cents=cents,
            owner_id=owner,
        )
    patch(tab, f"/api/lines/{default_line(tab)}", **line)
    add(tab, "/api/loans", name="Prêt", remaining_cents=100_001)
    assert bps(loan(tab)) == expected
    parts = [loan(tab, member) for member in (ALEX, SAM)]
    assert sum(part["remaining_cents"] for part in parts) == 100_001
    assert (
        sum(part["repayment"]["monthly_cents"] for part in parts)
        == (loan(tab)["repayment"]["monthly_cents"])
    )
    assert sum(portfolio(tab, m)["wealth"]["debt_cents"] for m in (ALEX, SAM)) == 100_001


def test_typed_shares_win_over_the_line(tab: Browser) -> None:
    patch(tab, f"/api/lines/{default_line(tab)}", owner_id=SAM)
    shares = [{"member_id": ALEX, "share_bp": 9_000}, {"member_id": SAM, "share_bp": 1_000}]
    ident = add(tab, "/api/loans", name="Prêt", remaining_cents=100, ownership=shares)
    assert bps(loan(tab)) == [9_000, 1_000]
    patch(tab, f"/api/loans/{ident}", ownership=None, owner_id=ALEX)
    assert bps(loan(tab)) == [10_000, 0]


def test_chosen_line_and_deletions(tab: Browser, world: World) -> None:
    default_line(tab)
    box = next(b["id"] for b in snapshot(tab)["boxes"] if b["name"] == "Transport")
    car = add(tab, "/api/lines", box_id=box, name="Auto", amount_cents=20_000, owner_id=SAM)
    ident = add(tab, "/api/loans", name="Auto", remaining_cents=500, repayment_line_id=car)
    item = loan(tab)
    assert (item["repayment"]["line_id"], item["repayment"]["automatic"], bps(item)) == (
        car,
        False,
        [0, 10_000],
    )
    assert tab.delete(f"/api/lines/{car}").status_code == 200
    item = loan(tab)
    assert (item["repayment_line_id"], item["repayment"]["automatic"]) == (car, True)
    # The choice sent back unchanged does not block another change.
    patch(tab, f"/api/loans/{ident}", name="Voiture", repayment_line_id=car)
    assert tab.post(f"/api/lines/{car}/restore").status_code == 200
    assert loan(tab)["repayment"]["line_id"] == car
    assert tab.delete(f"/api/lines/{car}").status_code == 200

    world.clock.advance(days=31)
    with world.maker() as maker:
        budget.startup_purge(AppContext(world.settings, maker, world.clock))
    with world.browser() as fresh:
        assert fresh.login().status_code == 200
        assert loan(fresh)["repayment_line_id"] is None
        patch(fresh, f"/api/loans/{ident}", repayment_line_id=default_line(fresh))
        patch(fresh, f"/api/loans/{ident}", repayment_line_id=None)
        assert loan(fresh)["repayment"]["automatic"] is True


def test_no_link_when_several_lines_could_repay(tab: Browser) -> None:
    default_line(tab)
    box = box_id(tab, "housing")
    add(tab, "/api/lines", box_id=box, name="Crédit travaux", amount_cents=1_000)
    add(tab, "/api/loans", name="Prêt", remaining_cents=500)
    assert loan(tab)["repayment"] is None
    assert bps(loan(tab)) == [5_000, 5_000]


def test_line_must_be_an_existing_spending_line(tab: Browser) -> None:
    pay = add(
        tab,
        "/api/lines",
        box_id=box_id(tab, "income"),
        name="Paie",
        amount_cents=1,
        owner_id=ALEX,
    )
    for line in (999_999, pay):
        response = tab.post(
            "/api/loans", {"name": "Prêt", "remaining_cents": 1, "repayment_line_id": line}
        )
        assert response.status_code == 422, response.text
