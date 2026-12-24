"""Holding lines, loans and the wealth summary through the API. Fictitious data."""

import sqlite3
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select

from foyer.backup import database, service
from foyer.backup.errors import BackupError
from foyer.db.models import InvestmentLine, LoanSnapshot
from foyer.services import demo
from tests.conftest import Browser, World

URL = "/api/investments"
LINES = "/api/holding-lines"
LOANS = "/api/loans"
ISIN = "ZZ0000000016"
PASSPHRASE = "plum-anchor-violin-meadow-cobalt"


@pytest.fixture
def tab(browser: Browser) -> Iterator[Browser]:
    assert browser.login().status_code == 200
    yield browser


def read(tab: Browser) -> dict[str, Any]:
    return tab.get(URL).json()


def holder(tab: Browser, kind: str = "pea", value: int = 5_000) -> int:
    response = tab.post(URL, {"name": "Enveloppe", "type": kind, "value_cents": value})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def security(**over: Any) -> dict[str, Any]:
    return {
        "name": "Fonds fictif",
        "isin": ISIN,
        "quantity": "2,5",
        "unit_cost": "10.00",
        "last_price": "12.40",
    } | over


def add_line(tab: Browser, item: int, body: dict[str, Any]) -> int:
    response = tab.post(f"{URL}/{item}/lines", body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_lines_drive_the_value(tab: Browser, world: World) -> None:
    item = holder(tab)
    line = add_line(tab, item, security())
    add_line(tab, item, {"kind": "cash", "name": "Liquidités", "cash_cents": 199})
    saved = read(tab)["investments"][0]
    assert saved["value_cents"] == 3_100 + 199
    assert saved["history"] == [{"date": "2026-03-01", "value_cents": 3_299}]
    assert (saved["gain_cents"], saved["gain_bp"]) == (600, 2_400)
    first, cash = saved["lines"]
    assert (first["quantity"], first["unit_cost"], first["last_price"]) == ("2.5", "10", "12.4")
    assert (first["value_cents"], first["gain_cents"], first["price_date"]) == (
        3_100,
        600,
        "2026-03-01",
    )
    assert (cash["kind"], cash["value_cents"], cash["gain_cents"]) == ("cash", 199, None)

    world.clock.advance(days=40)
    assert tab.login().status_code == 200
    assert tab.patch(f"{LINES}/{line}", {"last_price": "20"}).status_code == 200
    saved = read(tab)["investments"][0]
    assert saved["value_cents"] == 5_199
    assert saved["lines"][0]["price_date"] == "2026-04-10"
    assert [point["value_cents"] for point in saved["history"]] == [3_299, 5_199]


def test_typed_value_is_refused_while_there_are_lines(tab: Browser) -> None:
    item = holder(tab)
    line = add_line(tab, item, security())
    assert tab.patch(f"{URL}/{item}", {"value_cents": 1}).status_code == 422
    assert tab.patch(f"{URL}/{item}", {"value_cents": 3_100, "note": "n"}).status_code == 200
    assert tab.patch(f"{URL}/{item}", {"type": "livret"}).status_code == 422
    today = f"{URL}/{item}/snapshots/2026-03-01"
    assert tab.put(today, {"value_cents": 1}).status_code == 409
    assert tab.delete(today).status_code == 409
    assert tab.put(f"{URL}/{item}/snapshots/2026-01-01", {"value_cents": 7}).status_code == 200
    assert read(tab)["investments"][0]["value_cents"] == 3_100
    # Without lines the value stays and can be typed again.
    assert tab.delete(f"{LINES}/{line}").status_code == 200
    assert read(tab)["investments"][0]["value_cents"] == 3_100
    assert tab.patch(f"{URL}/{item}", {"value_cents": 1}).status_code == 200


def test_line_delete_undo_and_purge(tab: Browser, world: World) -> None:
    item = holder(tab)
    line = add_line(tab, item, security())
    add_line(tab, item, {"kind": "cash", "name": "Liquidités", "cash_cents": 100})
    assert tab.delete(f"{LINES}/{line}").status_code == 200
    assert read(tab)["investments"][0]["value_cents"] == 100
    assert tab.patch(f"{LINES}/{line}", {"name": "x"}).status_code == 404
    assert tab.post(f"{LINES}/{line}/restore").status_code == 200
    assert read(tab)["investments"][0]["value_cents"] == 3_200
    tab.delete(f"{LINES}/{line}")
    add_line(tab, item, security())
    assert tab.post(f"{LINES}/{line}/restore").status_code == 422  # ISIN taken again
    world.clock.advance(hours=25)
    with world.browser() as later:
        assert later.login().status_code == 200
        assert later.post(f"{LINES}/{line}/restore").status_code == 404
    with world.maker() as maker, maker() as db:
        assert db.scalar(select(func.count()).select_from(InvestmentLine)) == 2


@pytest.mark.parametrize(
    "body",
    [
        security(quantity=2.5),
        security(quantity="-1"),
        security(quantity="0"),
        security(quantity="1.000000001"),
        security(last_price="0"),
        security(last_price="1.0000001"),
        security(unit_cost=None),
        security(isin="ZZ0000000017"),
        security(price_date="2026-03-02"),
        security(cash_cents=1),
        security(quantity="999999999", last_price="999999999"),
        {"kind": "cash", "name": "L"},
        {"kind": "cash", "name": "L", "cash_cents": 1, "quantity": "1"},
    ],
)
def test_invalid_line(tab: Browser, body: dict[str, Any]) -> None:
    item = holder(tab)
    assert tab.post(f"{URL}/{item}/lines", body).status_code == 422
    assert read(tab)["investments"][0]["lines"] == []


def test_lines_are_refused_on_accounts_and_properties(tab: Browser) -> None:
    for kind in ("livret", "real_estate"):
        item = holder(tab, kind)
        assert tab.post(f"{URL}/{item}/lines", security()).status_code == 409


def test_property_loan_and_summary(tab: Browser, world: World) -> None:
    body = {
        "name": "Appartement fictif",
        "type": "real_estate",
        "value_cents": 20_000_000,
        "purchase_price_cents": 18_000_000,
    }
    assert tab.post(URL, body).status_code == 201
    loan = tab.post(LOANS, {"name": "Crédit", "remaining_cents": 25_000_000}).json()["id"]
    data = read(tab)
    assert data["investments"][0]["purchase_price_cents"] == 18_000_000
    wealth = data["wealth"]
    assert (wealth["assets_cents"], wealth["debt_cents"], wealth["net_cents"]) == (
        20_000_000,
        25_000_000,
        -5_000_000,
    )
    assert wealth["debt_share_bp"] == 12_500
    assert wealth["change_cents"] is None
    assert wealth["classes"][0]["wealth_class"] == "real_estate"
    assert wealth["classes"][-1]["holdings"][0]["name"] == "Crédit"
    assert [m["net_cents"] for m in wealth["members"]] == [-2_500_000, -2_500_000]

    world.clock.advance(days=40)
    assert tab.login().status_code == 200
    patch = {"remaining_cents": 24_900_000, "monthly_payment_cents": 100_000}
    assert tab.patch(f"{LOANS}/{loan}", patch).status_code == 200
    data = read(tab)
    assert data["wealth"]["change_cents"] == 100_000
    assert data["wealth"]["classes"][-1]["change_cents"] == 100_000
    assert len(data["loans"][0]["history"]) == 2


def test_loan_delete_undo_and_purge(tab: Browser, world: World) -> None:
    loan = tab.post(LOANS, {"name": "Crédit", "remaining_cents": 100}).json()["id"]
    assert tab.delete(f"{LOANS}/{loan}").json()["portfolio"]["wealth"]["debt_cents"] == 0
    assert tab.post(f"{LOANS}/{loan}/restore").json()["portfolio"]["wealth"]["debt_cents"] == 100
    tab.delete(f"{LOANS}/{loan}")
    world.clock.advance(hours=25)
    with world.browser() as later:
        assert later.login().status_code == 200
        assert later.post(f"{LOANS}/{loan}/restore").status_code == 404
    with world.maker() as maker, maker() as db:
        assert db.scalar(select(func.count()).select_from(LoanSnapshot)) == 0


@pytest.mark.parametrize(
    "over",
    [{"remaining_cents": -1}, {"remaining_cents": 1.5}, {"name": " "}, {"owner_id": 99}],
)
def test_invalid_loan(tab: Browser, over: dict[str, Any]) -> None:
    assert tab.post(LOANS, {"name": "C", "remaining_cents": 1} | over).status_code == 422


def test_demo_has_property_loan_and_lines(world: World) -> None:
    demo_world = World(replace(world.settings, demo=True), world.clock)
    for _ in range(2):
        with demo_world.browser() as tab:
            member = demo.DEMO_MEMBERS[0]
            assert tab.login(member.name, member.password).status_code == 200
            data = read(tab)
    assert len(data["loans"]) == 1
    assert sum(len(item["lines"]) for item in data["investments"]) == 6
    wealth = data["wealth"]
    assert wealth["net_cents"] == data["total_value_cents"] - 15_000_000 > 0
    assert wealth["change_cents"] is not None


def test_backup_covers_the_new_tables(tab: Browser, world: World, tmp_path: Path) -> None:
    add_line(tab, holder(tab), security())
    tab.post(LOANS, {"name": "C", "remaining_cents": 1})
    target = tmp_path / "save.foyerbak"
    manifest = service.export_backup(world.settings, target, PASSPHRASE, world.clock)
    for table in ("investment_lines", "loans", "loan_snapshots"):
        assert manifest.counts[table] == 1
    service.verify_backup(world.settings, target, PASSPHRASE)


@pytest.mark.parametrize("table", ["investment_lines", "loans", "loan_snapshots"])
def test_altered_schema_is_refused(world: World, tmp_path: Path, table: str) -> None:
    with database.connect(world.settings.database_path) as connection:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN extra TEXT")
    with pytest.raises(BackupError, match="schema"):
        database.check(world.settings.database_path, tmp_path)


def test_migration_keeps_existing_investments(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    database.upgrade(path, "0005")
    with database.connect(path) as connection:
        connection.execute(
            "INSERT INTO investments (name, type, value_cents, monthly_contribution_cents, note)"
            " VALUES ('Ancien', 'pea', 5, 0, '')"
        )
    database.upgrade(path)
    with database.connect(path) as connection:
        rows = connection.execute(
            "SELECT name, value_cents, purchase_price_cents FROM investments"
        ).fetchall()
    assert rows == [("Ancien", 5, None)]
    database.check(path, tmp_path)


@pytest.mark.parametrize("text", ["abc", "NaN", "1e99", "1.2.3", "-1", ""])
def test_corrupted_decimal_is_refused_by_the_database(
    tab: Browser, world: World, text: str
) -> None:
    add_line(tab, holder(tab), security())
    with (
        database.connect(world.settings.database_path) as connection,
        pytest.raises(sqlite3.IntegrityError),
    ):
        connection.execute("UPDATE investment_lines SET quantity = ?", (text,))


@pytest.mark.parametrize("column", ["quantity", "unit_cost", "last_price"])
def test_corrupted_line_does_not_break_the_portfolio(
    tab: Browser, world: World, column: str
) -> None:
    item = holder(tab)
    line = add_line(tab, item, security())
    with database.connect(world.settings.database_path) as connection:
        connection.execute("PRAGMA ignore_check_constraints=ON")
        connection.execute(f"UPDATE investment_lines SET {column} = 'abc'")  # noqa: S608
    response = tab.get(URL)
    assert response.status_code == 200
    (shown,) = response.json()["investments"][0]["lines"]
    assert shown[column] is None and shown["gain_cents"] is None
    assert response.json()["investments"][0]["value_cents"] == 3_100
    assert tab.patch(f"{LINES}/{line}", {"name": "X"}).status_code == 422
    assert tab.patch(f"{LINES}/{line}", {column: "2"}).status_code == 200
