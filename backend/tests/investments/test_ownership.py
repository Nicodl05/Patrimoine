"""Shares of common investments and loans. All amounts are fictitious."""

from dataclasses import replace
from typing import Any

import pytest

from foyer.services import demo
from tests.budget.test_api import ALEX, SAM, tab
from tests.budget.test_split_and_views import portfolio
from tests.conftest import Browser, World

__all__ = ["tab"]


def owned(first: int, second: int) -> list[dict[str, int]]:
    return [{"member_id": ALEX, "share_bp": first}, {"member_id": SAM, "share_bp": second}]


def post(tab: Browser, path: str, **body: Any) -> int:
    response = tab.post(path, body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def home(tab: Browser, **extra: Any) -> int:
    body = {"name": "Bien", "type": "real_estate", "value_cents": 1_000_001, **extra}
    return post(tab, "/api/investments", **body)


def loan_of(data: dict[str, Any]) -> dict[str, Any]:
    return data["loans"][0]


def assert_members_add_up(tab: Browser) -> None:
    household = portfolio(tab)
    first, second = portfolio(tab, ALEX), portfolio(tab, SAM)
    for key in ("assets_cents", "debt_cents", "net_cents"):
        assert first["wealth"][key] + second["wealth"][key] == household["wealth"][key]
    for key in ("value_cents", "debt_cents", "equity_cents"):
        total = household["wealth"]["real_estate"][key]
        parts = [data["wealth"]["real_estate"][key] for data in (first, second)]
        assert sum(parts) == total
    for index, data in enumerate((first, second)):
        assert data["wealth"]["members"][index] == household["wealth"]["members"][index]
        totals = household["member_totals"][index]
        assert data["total_value_cents"] == totals["value_cents"]
        for field in ("value_cents", "monthly_contribution_cents"):
            assert data["member_totals"][index][field] == totals[field]
        for field in ("by_zone", "by_asset_class"):
            assert sum(x["value_cents"] for x in data[field]) == data["total_value_cents"]
        for item in data["investments"]:
            if item["lines"]:
                assert item["value_cents"] == sum(x["value_cents"] for x in item["lines"])
    # A member without any investment has no month at all.
    series = [{x["month"]: x["total_cents"] for x in data["evolution"]} for data in (first, second)]
    for month in household["evolution"]:
        assert sum(x.get(month["month"], 0) for x in series) == month["total_cents"]


def test_uneven_shares_add_up_to_the_cent(tab: Browser) -> None:
    pea = post(tab, "/api/investments", name="PEA", type="pea", value_cents=0, ownership=None)
    for cents in (101, 103, 7):
        post(tab, f"/api/investments/{pea}/lines", kind="cash", name="Cash", cash_cents=cents)
    assert (
        tab.patch(f"/api/investments/{pea}", {"ownership": owned(3_333, 6_667)}).status_code == 200
    )
    home(tab, ownership=owned(3_700, 6_300), purchase_price_cents=800_001)
    post(tab, "/api/investments", name="CTO", type="cto", value_cents=501, owner_id=SAM)
    post(tab, "/api/loans", name="Prêt", remaining_cents=1_200_001, ownership=owned(6_000, 4_000))
    post(tab, "/api/loans", name="Auto", remaining_cents=333, monthly_payment_cents=11)
    assert_members_add_up(tab)
    first = portfolio(tab, ALEX)
    assert [x["value_cents"] for x in first["investments"]][1] == 370_000
    assert loan_of(first)["remaining_cents"] == 720_001
    assert loan_of(first)["ownership"] == owned(6_000, 4_000)


def test_loan_follows_the_only_common_property(tab: Browser) -> None:
    post(tab, "/api/loans", name="Prêt", remaining_cents=1_000)

    def effective() -> list[dict[str, int]]:
        for member in (None, ALEX):
            found = loan_of(portfolio(tab, member))
            assert found["ownership"] is None
        assert_members_add_up(tab)
        return found["effective_ownership"]

    assert effective() == owned(5_000, 5_000)
    first = home(tab, ownership=owned(3_700, 6_300))
    assert effective() == owned(3_700, 6_300)
    assert loan_of(portfolio(tab, ALEX))["remaining_cents"] == 370
    second = home(tab)
    assert effective() == owned(5_000, 5_000)
    assert tab.delete(f"/api/investments/{second}").status_code == 200
    assert effective() == owned(3_700, 6_300)
    assert tab.patch(f"/api/investments/{first}", {"owner_id": SAM}).status_code == 200
    assert effective() == owned(5_000, 5_000)


def test_an_owner_clears_the_shares(tab: Browser) -> None:
    item = home(tab, ownership=owned(3_700, 6_300))
    loan = post(tab, "/api/loans", name="Prêt", remaining_cents=9, ownership=owned(1, 9_999))
    for path in (f"/api/investments/{item}", f"/api/loans/{loan}"):
        assert tab.patch(path, {"owner_id": SAM}).status_code == 200
    data = portfolio(tab)
    assert data["investments"][0]["ownership"] is None
    assert loan_of(data)["ownership"] is None
    assert loan_of(data)["effective_ownership"] == owned(0, 10_000)
    assert tab.patch(f"/api/loans/{loan}", {"owner_id": None}).status_code == 200
    assert loan_of(portfolio(tab))["effective_ownership"] == owned(5_000, 5_000)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"ownership": owned(3_700, 6_299)}, "100 %"),
        ({"ownership": owned(10_000, 0)[:1]}, "deux membres"),
        ({"ownership": [owned(5_000, 5_000)[0]] * 2}, "deux membres"),
        ({"ownership": owned(5_000, 5_000), "owner_id": ALEX}, "communs"),
    ],
)
@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/investments", {"name": "Bien", "type": "real_estate", "value_cents": 1}),
        ("/api/loans", {"name": "Prêt", "remaining_cents": 1}),
    ],
)
def test_wrong_shares_are_refused(
    tab: Browser, path: str, body: dict[str, Any], change: dict[str, Any], message: str
) -> None:
    created = tab.post(path, body | change)
    assert (created.status_code, message in created.text) == (422, True)
    item = post(tab, path, **body)
    patched = tab.patch(f"{path}/{item}", change)
    assert (patched.status_code, message in patched.text) == (422, True)


def test_demo_shares(world: World) -> None:
    demo_world = World(replace(world.settings, demo=True), world.clock)
    with demo_world.browser() as tab:
        member = demo.DEMO_MEMBERS[0]
        assert tab.login(member.name, member.password).status_code == 200
        data = portfolio(tab)
        flat = next(x for x in data["investments"] if x["name"] == "Appartement")
        assert [x["share_bp"] for x in flat["ownership"]] == [3_700, 6_300]
        assert loan_of(data)["ownership"] is None  # follows its repayment line
        assert loan_of(data)["repayment"]["automatic"] is True
        assert [x["share_bp"] for x in loan_of(data)["effective_ownership"]] == [6_000, 4_000]
        assert_members_add_up(tab)
