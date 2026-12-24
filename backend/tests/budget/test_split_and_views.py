"""Percent split, view of one member, and amounts of 0."""

from dataclasses import replace
from typing import Any

import pytest

from foyer.domain import budget as rules
from foyer.domain.member_view import first_parts
from foyer.services import demo
from tests.budget.test_api import ALEX, SAM, add, box, budget, tab
from tests.conftest import Browser, World

__all__ = ["tab"]


def percent(first: int, second: int) -> dict[str, Any]:
    return {
        "split_mode": "percent",
        "percent_shares": [
            {"member_id": ALEX, "share_bp": first},
            {"member_id": SAM, "share_bp": second},
        ],
    }


def line(data: dict[str, Any], line_id: int) -> dict[str, Any]:
    return next(item for b in data["boxes"] for item in b["lines"] if item["id"] == line_id)


def amounts(item: dict[str, Any]) -> list[int]:
    return [share["amount_cents"] for share in item["shares"]]


def portfolio(tab: Browser, member: int | None = None) -> dict[str, Any]:
    response = tab.get("/api/investments" + ("" if member is None else f"?member={member}"))
    assert response.status_code == 200, response.text
    return response.json()


def view(tab: Browser, member: int) -> dict[str, Any]:
    response = tab.get(f"/api/budget?member={member}")
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize(
    ("total", "shares", "expected"),
    [
        (10_001, (6_000, 4_000), (6_001, 4_000)),
        (101, (0, 10_000), (0, 101)),
        (101, (10_000, 0), (101, 0)),
        (0, (6_000, 4_000), (0, 0)),
    ],
)
def test_percent_shares_add_up(total: int, shares: rules.Pair, expected: rules.Pair) -> None:
    assert rules.split(total, "percent", percent=shares) == expected


@pytest.mark.parametrize("box_name", ["Logement", "Alimentation"])
def test_percent_line_on_post_and_patch(tab: Browser, box_name: str) -> None:
    item = add(tab, box_name, 1_000_00, frequency="quarterly", **percent(6_000, 4_000))
    found = line(budget(tab), item)
    assert amounts(found) == [20_000, 13_333]
    assert found["percent_shares"] == percent(6_000, 4_000)["percent_shares"]
    assert tab.patch(f"/api/lines/{item}", {"amount_cents": 0}).status_code == 200
    assert amounts(line(budget(tab), item)) == [0, 0]
    assert tab.patch(f"/api/lines/{item}", percent(2_500, 7_500)).status_code == 200
    assert line(budget(tab), item)["percent_shares"][0]["share_bp"] == 2_500
    assert tab.patch(f"/api/lines/{item}", {"split_mode": "equal"}).status_code == 200
    assert line(budget(tab), item)["percent_shares"] is None


@pytest.mark.parametrize(
    "change",
    [
        percent(6_000, 3_999),
        {"split_mode": "percent"},
        {"split_mode": "percent", "percent_shares": [{"member_id": ALEX, "share_bp": 5_000}] * 2},
    ],
)
def test_wrong_percentages_are_refused(tab: Browser, change: dict[str, Any]) -> None:
    item = add(tab, "Logement", 1_000)
    response = tab.patch(f"/api/lines/{item}", change)
    assert response.status_code == 422
    assert "pourcentage" in response.text


@pytest.mark.parametrize("mode", ["equal", "income", "fixed", "percent"])
def test_zero_amount_with_any_split(tab: Browser, mode: str) -> None:
    extra: dict[str, Any] = {"split_mode": mode}
    if mode == "fixed":
        extra["fixed_shares"] = [{"member_id": m, "amount_cents": 0} for m in (ALEX, SAM)]
    if mode == "percent":
        extra = percent(10_000, 0)
    item = add(tab, "Logement", 0, **extra)
    data = budget(tab)
    assert amounts(line(data, item)) == [0, 0]
    assert data["household"]["remainder_cents"] == 0


def test_box_without_line(tab: Browser) -> None:
    created = tab.post("/api/boxes", {"name": "Vide"}).json()
    for data in (created["budget"], view(tab, ALEX)):
        empty = box(data, "Vide")
        assert (empty["monthly_cents"], empty["share_bp"], empty["lines"]) == (0, 0, [])


def test_member_view_of_the_budget(tab: Browser) -> None:
    add(tab, "Revenus", 300_000, owner_id=ALEX)
    add(tab, "Revenus", 200_000, owner_id=SAM)
    loan = add(tab, "Logement", 100_001, **percent(6_000, 4_000))
    by_income = add(tab, "Alimentation", 10_001, split_mode="income")
    own = add(tab, "Transport", 5_000, owner_id=SAM)
    add(tab, "Épargne", 7_001)
    household = budget(tab)
    first, second = view(tab, ALEX), view(tab, SAM)
    for index, data in enumerate((first, second)):
        mine = household["member_totals"][index]
        expected = {k: v for k, v in mine.items() if k != "member_id"}
        assert data["household"] == expected
        assert data["member_totals"][index] == mine
        assert data["member_totals"][1 - index]["income_cents"] == 0
        for found in data["boxes"]:
            assert found["monthly_cents"] == sum(x["monthly_cents"] for x in found["lines"])
            assert found["member_totals"][1 - index]["amount_cents"] == 0
        outgoing = ("taxes_cents", "spending_cents", "savings_cents")
        assert data["pies"][0]["total_cents"] == sum(mine[key] for key in outgoing)
        # What was typed stays as it is, so that the line can still be edited.
        assert line(data, loan)["amount_cents"] == 100_001
        assert amounts(line(data, by_income)) == [6_001, 4_000]
    assert line(first, loan)["monthly_cents"] == 60_001
    assert line(second, loan)["monthly_cents"] == 40_000
    assert own not in [x["id"] for b in first["boxes"] for x in b["lines"]]
    assert line(second, own)["monthly_cents"] == 5_000
    assert budget(tab) == household


@pytest.mark.parametrize("path", ["/api/budget", "/api/investments"])
def test_unknown_member(tab: Browser, path: str) -> None:
    assert tab.get(f"{path}?member=99").status_code == 404


@pytest.mark.parametrize("bp", [0, 1, 3_700, 5_000, 6_000, 9_999, 10_000])
def test_parts_add_up_to_the_share_of_the_total(bp: int) -> None:
    values = [3, 4, 5, 7, 0, 1, 100_001]
    for round_up in (True, False):
        parts = first_parts([(value, bp) for value in values], round_up)
        exact = sum(values) * bp
        assert sum(part.cents for part in parts) == (exact + 9_999 * round_up) // 10_000
        assert all(0 <= part.cents <= value for part, value in zip(parts, values, strict=True))


def test_member_view_of_the_investments(tab: Browser) -> None:
    def post(path: str, **body: Any) -> int:
        response = tab.post(path, body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    pea = post("/api/investments", name="PEA commun", type="pea", value_cents=0)
    for cents in (101, 103, 7):
        post(f"/api/investments/{pea}/lines", kind="cash", name="Cash", cash_cents=cents)
    # Unallocated: a bucket of an odd shared amount can differ by one cent between both views.
    unallocated: dict[str, Any] = {"zones": {}, "asset_classes": {}}
    post("/api/investments", name="Livret", type="livret", value_cents=333, **unallocated)
    home = {"type": "real_estate", "value_cents": 1_000_001, "purchase_price_cents": 800_000}
    post("/api/investments", name="Bien", **home)
    post("/api/investments", name="CTO", type="cto", value_cents=500, owner_id=SAM)
    post("/api/loans", name="Prêt", remaining_cents=1_200_001)
    household = portfolio(tab)
    assert household["wealth"]["real_estate"] == {
        "value_cents": 1_000_001,
        "debt_cents": 1_200_001,
        "equity_cents": -200_000,
        "purchase_price_cents": 800_000,
    }
    for index, member in enumerate((ALEX, SAM)):
        data = portfolio(tab, member)
        wealth, expected = data["wealth"], household["wealth"]["members"][index]
        assert wealth["members"][index] == expected
        assert wealth["members"][1 - index]["net_cents"] == 0
        assert (wealth["assets_cents"], wealth["debt_cents"], wealth["net_cents"]) == (
            expected["assets_cents"],
            expected["debt_cents"],
            expected["net_cents"],
        )
        totals = household["member_totals"][index]
        # The share is of the total shown, here entirely the member's.
        assert data["member_totals"][index] == totals | {"share_bp": 10_000}
        assert data["total_value_cents"] == totals["value_cents"]
        for item in data["investments"]:
            if item["lines"]:
                assert item["value_cents"] == sum(x["value_cents"] for x in item["lines"])
        assert wealth["real_estate"]["purchase_price_cents"] == 400_000
    assert "CTO" not in [item["name"] for item in portfolio(tab, ALEX)["investments"]]
    assert portfolio(tab) == household


def test_zero_investments_property_and_loan(tab: Browser) -> None:
    for kind in ("pea", "livret", "real_estate"):
        body = {"name": kind, "type": kind, "value_cents": 0, "purchase_price_cents": 0}
        assert tab.post("/api/investments", body).status_code == 201
    assert tab.post("/api/loans", {"name": "Prêt", "remaining_cents": 0}).status_code == 201
    first = portfolio(tab)["investments"][0]["id"]
    cash = {"kind": "cash", "name": "Cash", "cash_cents": 0}
    assert tab.post(f"/api/investments/{first}/lines", cash).status_code == 201
    for member in (None, ALEX):
        data = portfolio(tab, member)
        assert data["total_value_cents"] == 0
        assert data["wealth"]["net_cents"] == 0
        assert data["wealth"]["real_estate"]["equity_cents"] == 0


def test_demo_figures(world: World) -> None:
    demo_world = World(replace(world.settings, demo=True), world.clock)
    with demo_world.browser() as tab:
        member = demo.DEMO_MEMBERS[0]
        assert member.name == "Nico"
        assert tab.login(member.name, member.password).status_code == 200
        data = portfolio(tab)
        wealth = data["wealth"]
        assert (wealth["assets_cents"], wealth["debt_cents"], wealth["net_cents"]) == (
            37_000_000,
            21_200_000,
            15_800_000,
        )
        assert wealth["change_cents"] == 211_266
        assert {g["wealth_class"]: g["value_cents"] for g in wealth["classes"]} == {
            "real_estate": 26_500_000,
            "pea": 4_260_000,
            "scpi": 2_000_000,
            "cash": 1_840_000,
            "cto": 1_420_000,
            "crypto": 980_000,
            "assurance_vie": 0,
            "other": 0,
            "loan": 21_200_000,
        }
        pea = next(i for i in data["investments"] if i["name"] == "PEA Nico")
        assert [x["value_cents"] for x in pea["lines"]] == [2_740_000, 1_130_000, 390_000]
        loan = next(
            x for x in box(budget(tab), "Logement")["lines"] if x["name"] == "Prêt immobilier"
        )
        assert loan["split_mode"] == "percent"
        assert amounts(loan) == [67_200, 44_800]
