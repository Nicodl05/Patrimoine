"""Details of a property and of a loan. All data is fictitious; today is 2026-03-01."""

from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from foyer.backup import database
from foyer.services import demo
from tests.budget.test_api import ALEX, SAM, tab
from tests.budget.test_split_and_views import portfolio
from tests.conftest import Browser, World

__all__ = ["tab"]

# 1 200 € at 0 % over 12 months from 2026-01-10: 100 € a month, two paid on 2026-03-01.
TERMS: dict[str, Any] = {
    "principal_cents": 120_000,
    "rate_bp": 0,
    "start_date": "2026-01-10",
    "duration_months": 12,
}
AUTO = TERMS | {"balance_mode": "auto"}


def add(tab: Browser, path: str, **body: Any) -> int:
    response = tab.post(path, body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def patch(tab: Browser, path: str, **body: Any) -> None:
    response = tab.patch(path, body)
    assert response.status_code == 200, response.text


def loan(tab: Browser, member: int | None = None) -> dict[str, Any]:
    return portfolio(tab, member)["loans"][0]


def points(item: dict[str, Any]) -> list[tuple[str, int]]:
    return [(point["date"], point["value_cents"]) for point in item["history"]]


def test_manual_loan_is_unchanged_and_may_show_the_computation(tab: Browser) -> None:
    ident = add(tab, "/api/loans", name="Prêt", remaining_cents=5_000)
    item = loan(tab)
    assert (item["balance_mode"], item["computed"], item["remaining_cents"]) == (
        "manual",
        None,
        5_000,
    )
    patch(tab, f"/api/loans/{ident}", lender=" Banque Exemple ", **TERMS)
    item = loan(tab)
    assert (item["lender"], item["remaining_cents"]) == ("Banque Exemple", 5_000)
    assert item["computed"] == {
        "monthly_payment_cents": 10_000,
        "remaining_cents": 100_000,
        "repaid_cents": 20_000,
        "interest_remaining_cents": 0,
        "end_date": "2026-12-10",
    }


def test_automatic_loan_follows_the_calendar(tab: Browser, world: World) -> None:
    ident = add(tab, "/api/loans", name="Prêt", **AUTO)
    item = loan(tab)
    assert (item["remaining_cents"], item["monthly_payment_cents"]) == (100_000, 10_000)
    assert portfolio(tab)["wealth"]["debt_cents"] == 100_000
    world.clock.advance(days=45)  # 2026-04-15, two more instalments
    assert tab.login().status_code == 200
    data = portfolio(tab)
    assert points(data["loans"][0]) == [
        ("2026-03-01", 100_000),
        ("2026-03-10", 90_000),
        ("2026-04-10", 80_000),
    ]
    # Capital repaid since the end of March raises the net worth.
    assert data["wealth"]["change_cents"] == 10_000
    assert data["wealth"]["members"][0]["debt_cents"] == 40_000
    # What is typed for a computed field is ignored.
    patch(tab, f"/api/loans/{ident}", remaining_cents=1, monthly_payment_cents=2, note="ok")
    assert loan(tab)["remaining_cents"] == 80_000


def test_past_history_survives_the_automatic_mode_and_back(tab: Browser, world: World) -> None:
    ident = add(tab, "/api/loans", name="Prêt", remaining_cents=111_000)
    world.clock.advance(days=2)  # 2026-03-03
    assert tab.login().status_code == 200
    patch(tab, f"/api/loans/{ident}", **AUTO)
    assert points(loan(tab)) == [("2026-03-01", 111_000), ("2026-03-03", 100_000)]
    world.clock.advance(days=43)  # 2026-04-15
    assert tab.login().status_code == 200
    expected = [
        ("2026-03-01", 111_000),
        ("2026-03-03", 100_000),
        ("2026-03-10", 90_000),
        ("2026-04-10", 80_000),
    ]
    assert points(loan(tab)) == expected
    patch(tab, f"/api/loans/{ident}", balance_mode="manual")
    item = loan(tab)
    assert (item["balance_mode"], item["remaining_cents"]) == ("manual", 80_000)
    assert points(item) == [*expected, ("2026-04-15", 80_000)]
    patch(tab, f"/api/loans/{ident}", remaining_cents=70_000)
    assert loan(tab)["remaining_cents"] == 70_000


def test_member_view_of_the_computed_amounts_adds_up(tab: Browser) -> None:
    shares = [{"member_id": ALEX, "share_bp": 3_700}, {"member_id": SAM, "share_bp": 6_300}]
    add(tab, "/api/loans", name="Prêt", ownership=shares, borrower_insurance_cents=1_001, **AUTO)
    whole = loan(tab)
    parts = [loan(tab, member) for member in (ALEX, SAM)]
    for key in ("remaining_cents", "principal_cents", "borrower_insurance_cents"):
        assert sum(part[key] for part in parts) == whole[key]
    for key in ("remaining_cents", "repaid_cents", "monthly_payment_cents"):
        assert sum(part["computed"][key] for part in parts) == whole["computed"][key]


@pytest.mark.parametrize("missing", list(TERMS))
def test_automatic_mode_needs_every_term(tab: Browser, missing: str) -> None:
    body = {key: value for key, value in AUTO.items() if key != missing}
    response = tab.post("/api/loans", {"name": "Prêt", **body})
    assert response.status_code == 422
    assert response.json()["fields"] == [f"body.{missing}"]
    assert "calcul automatique" in response.json()["title"]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"balance_mode": "manual"},
        {**AUTO, "duration_months": 0},
        {**AUTO, "duration_months": 481},
        {**AUTO, "rate_bp": 10_001},
        {**AUTO, "start_date": "9999-01-01"},
        {**AUTO, "principal_cents": 100_000_000_000, "rate_bp": 10_000, "duration_months": 1},
    ],
)
def test_wrong_loans_are_refused(tab: Browser, body: dict[str, Any]) -> None:
    assert tab.post("/api/loans", {"name": "Prêt", **body}).status_code == 422


def test_property_details(tab: Browser) -> None:
    details = {
        "purchase_date": "2020-02-29",
        "notary_fees_cents": 1_000_001,
        "surface_m2": "62,50",
        "home_insurer": "Assurance Exemple",
        "home_insurance_cents": 10_000,
        "home_insurance_frequency": "quarterly",
    }
    base = {"name": "Bien", "type": "real_estate", "value_cents": 1}
    ident = add(tab, "/api/investments", property=details, **base)
    item = portfolio(tab)["investments"][0]
    assert item["property"] == details | {"surface_m2": "62.5"}
    assert item["home_insurance_monthly_cents"] == 3_333
    halves = [portfolio(tab, member)["investments"][0] for member in (ALEX, SAM)]
    assert sum(half["property"]["notary_fees_cents"] for half in halves) == 1_000_001

    patch(tab, f"/api/investments/{ident}", name="Maison")
    assert portfolio(tab)["investments"][0]["property"]["surface_m2"] == "62.5"
    # A given object replaces the details; without a frequency the amount is monthly.
    patch(tab, f"/api/investments/{ident}", property={"home_insurance_cents": 900})
    item = portfolio(tab)["investments"][0]
    assert item["property"]["surface_m2"] is None
    assert item["home_insurance_monthly_cents"] == 900
    patch(tab, f"/api/investments/{ident}", property=None)
    item = portfolio(tab)["investments"][0]
    assert (item["property"], item["home_insurance_monthly_cents"]) == (None, None)


@pytest.mark.parametrize(
    "details",
    [
        {"surface_m2": "0"},
        {"surface_m2": "1.234"},
        {"surface_m2": 3},
        {"purchase_date": "2090-01-01"},
    ],
)
def test_wrong_property_details(tab: Browser, details: dict[str, Any]) -> None:
    body = {"name": "Bien", "type": "real_estate", "value_cents": 1, "property": details}
    assert tab.post("/api/investments", body).status_code == 422


def test_other_types_have_no_property_details(tab: Browser) -> None:
    add(
        tab, "/api/investments", name="PEA", type="pea", value_cents=1, property={"surface_m2": "9"}
    )
    assert portfolio(tab)["investments"][0]["property"] is None


def test_demo_loan(world: World) -> None:
    demo_world = World(replace(world.settings, demo=True), world.clock)
    with demo_world.browser() as tab:
        member = demo.DEMO_MEMBERS[0]
        assert tab.login(member.name, member.password).status_code == 200
        item = loan(tab)
        assert (item["balance_mode"], item["remaining_cents"]) == ("auto", 21_200_000)
        assert len(item["history"]) == 6


def test_migration_keeps_existing_loans_manual(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    database.upgrade(path, "0009")
    with database.connect(path) as connection:
        connection.execute("INSERT INTO loans (name, remaining_cents, note) VALUES ('Prêt', 5, '')")
        connection.execute(
            "INSERT INTO loan_snapshots (loan_id, on_date, remaining_cents) VALUES (1, ?, 5)",
            (date(2026, 1, 1).isoformat(),),
        )
    database.upgrade(path)
    with database.connect(path) as connection:
        assert connection.execute("SELECT balance_mode FROM loans").fetchall() == [("manual",)]
        assert connection.execute("SELECT count(*) FROM loan_snapshots").fetchone() == (1,)
