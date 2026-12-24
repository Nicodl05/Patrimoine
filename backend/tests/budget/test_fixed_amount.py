"""A fixed split line takes its amount from the two members' shares."""

from collections.abc import Iterator
from typing import Any

import pytest

from tests.budget.test_api import ALEX, SAM, add, box, budget
from tests.conftest import Browser


@pytest.fixture
def tab(browser: Browser) -> Iterator[Browser]:
    assert browser.login().status_code == 200
    yield browser


def fixed(first: int, second: int) -> dict[str, Any]:
    return {
        "split_mode": "fixed",
        "fixed_shares": [
            {"member_id": ALEX, "amount_cents": first},
            {"member_id": SAM, "amount_cents": second},
        ],
    }


def body(tab: Browser, **over: Any) -> dict[str, Any]:
    return {"box_id": box(budget(tab), "Logement")["id"], "name": "Prêt"} | over


def stored(tab: Browser) -> tuple[int, int]:
    line = box(budget(tab), "Logement")["lines"][0]
    return line["amount_cents"], line["monthly_cents"]


@pytest.mark.parametrize(
    ("frequency", "months"), [("monthly", 1), ("quarterly", 3), ("annual", 12)]
)
def test_create_derives_amount(tab: Browser, frequency: str, months: int) -> None:
    response = tab.post("/api/lines", body(tab, frequency=frequency, **fixed(70_001, 30_000)))
    assert response.status_code == 201, response.text
    assert stored(tab) == (100_001 * months, 100_001)


def test_patch_derives_amount(tab: Browser) -> None:
    url = f"/api/lines/{add(tab, 'Logement', 1_000)}"
    assert tab.patch(url, fixed(800, 500)).status_code == 200
    assert stored(tab) == (1_300, 1_300)
    shares = {"fixed_shares": fixed(900, 500)["fixed_shares"]}
    assert tab.patch(url, shares).status_code == 200
    assert stored(tab) == (1_400, 1_400)


def test_patch_keeps_a_matching_amount(tab: Browser) -> None:
    line_id = add(tab, "Logement", 1_000, frequency="quarterly", **fixed(200, 133))
    assert tab.patch(f"/api/lines/{line_id}", fixed(200, 133)).status_code == 200
    assert stored(tab) == (1_000, 333)


def test_simulate_and_apply_derive_amount(tab: Browser) -> None:
    create = {"op": "line.create", "temp_id": -1, "data": body(tab, **fixed(600, 400))}
    update = {"op": "line.update", "id": -1, "data": fixed(700, 400)}
    for path in ("/api/budget/simulate", "/api/budget/apply"):
        response = tab.post(path, {"operations": [create, update]})
        assert response.status_code == 200, response.text
        assert box(response.json(), "Logement")["monthly_cents"] == 1_100


@pytest.mark.parametrize(
    ("over", "field"),
    [
        ({}, "body.amount_cents"),
        ({"split_mode": "fixed"}, "body.fixed_shares"),
        ({"owner_id": ALEX, **fixed(1, 2)}, "body.amount_cents"),
        (fixed(100_000_000_000, 1), "body.fixed_shares"),
    ],
)
def test_amount_still_required_or_bounded(tab: Browser, over: dict[str, Any], field: str) -> None:
    response = tab.post("/api/lines", body(tab, **over))
    assert response.status_code == 422, response.text
    assert response.json()["fields"] == [field]
