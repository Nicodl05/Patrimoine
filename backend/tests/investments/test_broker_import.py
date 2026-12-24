"""Broker positions import. The fixture is entirely fictitious."""

from collections.abc import Iterator
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from foyer.importers import broker_csv
from foyer.services import demo, holdings
from tests.conftest import Browser, World

URL = "/api/investments"
PREVIEW = "/api/investments/import/preview"
CONFIRM = "/api/investments/import/confirm"
FIXTURE = (Path(__file__).parents[1] / "fixtures" / "broker_positions.csv").read_bytes()
CONTENT = FIXTURE.decode("utf-8")
HEADER = (
    "name;isin;quantity;buyingPrice;lastPrice;intradayVariation;amount;amountVariation;variation"
)
TOTAL = 25_500 + 300_100


@pytest.fixture
def tab(browser: Browser) -> Iterator[Browser]:
    assert browser.login().status_code == 200
    yield browser


@pytest.fixture
def pea(tab: Browser) -> int:
    body = {"name": "PEA fictif", "type": "pea", "value_cents": 999}
    return tab.post(URL, body).json()["id"]


def call(tab: Browser, url: str, item: int, content: str = CONTENT, **extra: Any) -> Any:
    response = tab.post(url, {"investment_id": item, "content": content} | extra)
    assert response.status_code == 200, response.text
    return response.json()


def saved(tab: Browser) -> dict[str, Any]:
    return tab.get(URL).json()["investments"][0]


def test_parse_reads_bom_commas_and_odd_spaces() -> None:
    assert CONTENT.startswith("\ufeff")
    parsed = broker_csv.parse(CONTENT)
    assert not parsed.errors
    second = parsed.rows[1]
    assert not second.errors and not second.warnings
    assert (second.quantity, second.unit_cost, second.last_price) == (
        Decimal("2.5"),
        Decimal(1000),
        Decimal("1200.4"),
    )


def test_preview_writes_nothing(tab: Browser, pea: int) -> None:
    plan = call(tab, PREVIEW, pea)
    assert plan["valid"] and plan["replaces_manual_value"]
    assert [row["status"] for row in plan["rows"]] == ["new", "new"]
    assert (plan["current_value_cents"], plan["new_value_cents"]) == (999, TOTAL)
    assert plan["price_date"] == "2026-03-01"
    assert saved(tab)["lines"] == []


def test_import_twice_changes_nothing(tab: Browser, pea: int, world: World) -> None:
    result = call(tab, CONFIRM, pea)
    assert (result["created_count"], result["updated_count"]) == (2, 0)
    before = saved(tab)
    assert before["value_cents"] == TOTAL
    assert before["lines"][0]["price_source"] == "csv"
    world.clock.advance(days=2)
    assert tab.login().status_code == 200
    again = call(tab, CONFIRM, pea)
    assert (again["created_count"], again["updated_count"], again["unchanged_count"]) == (0, 0, 2)
    after = saved(tab)
    assert (after["lines"], after["history"]) == (before["lines"], before["history"])


def test_reimport_updates_and_deletes_only_on_request(tab: Browser, pea: int) -> None:
    call(tab, CONFIRM, pea)
    cash = {"kind": "cash", "name": "Liquidités", "cash_cents": 100}
    assert tab.post(f"{URL}/{pea}/lines", cash).status_code == 201
    shorter = f"{HEADER}\nFonds Monde fictif;ZZ0000000016;12;20,00;25,50;;;;\n"
    plan = call(tab, PREVIEW, pea, shorter)
    assert [row["status"] for row in plan["rows"]] == ["changed"]
    (gone,) = plan["absent"]
    assert (gone["isin"], gone["value_cents"]) == ("ZZ0000000024", 300_100)
    assert plan["new_value_cents"] == 30_600 + 100

    call(tab, CONFIRM, pea, shorter)
    assert saved(tab)["value_cents"] == 30_600 + 300_100 + 100
    result = call(tab, CONFIRM, pea, shorter, delete_line_ids=[gone["line_id"]])
    assert result["removed_line_ids"] == [gone["line_id"]]
    assert saved(tab)["value_cents"] == 30_700
    assert tab.post(f"/api/holding-lines/{gone['line_id']}/restore").status_code == 200
    assert saved(tab)["value_cents"] == 30_700 + 300_100


def test_only_absent_lines_can_be_deleted(tab: Browser, pea: int) -> None:
    call(tab, CONFIRM, pea)
    line = saved(tab)["lines"][0]["id"]
    body = {"investment_id": pea, "content": CONTENT, "delete_line_ids": [line]}
    assert tab.post(CONFIRM, body).status_code == 409


@pytest.mark.parametrize(
    "row",
    [
        "A;ZZ0000000017;1;1;1;;;;",
        "A;ZZ0000000016;-1;1;1;;;;",
        "A;ZZ0000000016;0;1;1;;;;",
        "A;ZZ0000000016;1;1.5;1;;;;",
        "A;ZZ0000000016;1;1;0;;;;",
        ";ZZ0000000016;1;1;1;;;;",
        "A;ZZ0000000016;999999999;1;999999999;;;;",
        "A;ZZ0000000016;1;1;1;;;;;extra",
        "A;ZZ0000000016;1;1;1;;;;\nB;ZZ0000000016;1;1;1;;;;",
    ],
)
def test_invalid_row_blocks_the_whole_import(tab: Browser, pea: int, row: str) -> None:
    content = f"{HEADER}\n{row}\n"
    assert call(tab, PREVIEW, pea, content)["valid"] is False
    assert tab.post(CONFIRM, {"investment_id": pea, "content": content}).status_code == 422
    assert saved(tab)["lines"] == []


@pytest.mark.parametrize(
    "content",
    [
        "",
        HEADER,
        "name;isin\nA;B\n",
        "x" * 100_001,
        f"{HEADER}\n\ufffd\n",
        f"{HEADER}{';c' * 30}\n",
        HEADER + "\n" + "A;ZZ0000000016;1;1;1;;;;\n" * 501,
        f'{HEADER}\n"A;\n',
    ],
)
def test_unreadable_file(tab: Browser, pea: int, content: str) -> None:
    plan = call(tab, PREVIEW, pea, content)
    assert plan["valid"] is False
    assert plan["errors"] or any(row["errors"] for row in plan["rows"])


def test_amount_mismatch_is_only_a_warning(tab: Browser, pea: int) -> None:
    plan = call(tab, PREVIEW, pea, f"{HEADER}\nA;ZZ0000000016;10;1;2;;25,00;;\n")
    assert plan["valid"] and plan["rows"][0]["warnings"]


def test_body_size_holder_type_and_date_are_checked(tab: Browser, pea: int) -> None:
    body = {"investment_id": pea, "content": "x" * 600_000}
    assert tab.post(PREVIEW, body).status_code == 413
    other = tab.post(URL, {"name": "L", "type": "livret", "value_cents": 0}).json()["id"]
    assert tab.post(PREVIEW, {"investment_id": other, "content": CONTENT}).status_code == 422
    assert tab.post(PREVIEW, {"investment_id": 999, "content": CONTENT}).status_code == 404
    late = {"investment_id": pea, "content": CONTENT, "price_date": "2026-03-02"}
    assert tab.post(CONFIRM, late).status_code == 422


@pytest.mark.parametrize("url", [PREVIEW, CONFIRM])
def test_refused_in_demo(world: World, url: str) -> None:
    demo_world = World(replace(world.settings, demo=True), world.clock)
    with demo_world.browser() as tab:
        member = demo.DEMO_MEMBERS[0]
        assert tab.login(member.name, member.password).status_code == 200
        assert tab.post(url, {"investment_id": 1, "content": CONTENT}).status_code == 403


def one_row(price: str, name: str = "Fonds fictif", quantity: str = "10") -> str:
    return f"{HEADER}\n{name};ZZ0000000016;{quantity};1;{price};;;;\n"


def test_older_price_date_keeps_the_newer_price(tab: Browser, pea: int) -> None:
    call(tab, CONFIRM, pea, one_row("20"), price_date="2026-02-20")
    older = one_row("15", quantity="11")
    plan = call(tab, PREVIEW, pea, older, price_date="2026-02-01")
    (row,) = plan["rows"]
    assert (row["last_price"], row["value_cents"]) == ("20", 22_000)
    assert "conservé" in row["warnings"][0]
    call(tab, CONFIRM, pea, older, price_date="2026-02-01")
    (line,) = saved(tab)["lines"]
    assert (line["quantity"], line["last_price"], line["price_date"]) == ("11", "20", "2026-02-20")

    flag = {"price_date": "2026-02-01", "overwrite_newer_price": True}
    assert "remplacé" in call(tab, PREVIEW, pea, older, **flag)["rows"][0]["warnings"][0]
    call(tab, CONFIRM, pea, older, **flag)
    (line,) = saved(tab)["lines"]
    assert (line["last_price"], line["price_date"]) == ("15", "2026-02-01")


@pytest.mark.parametrize(
    ("price_date", "snapshot"), [("2026-03-05", "2026-03-05"), ("2026-02-01", "2026-03-10")]
)
def test_snapshot_date_of_an_import(
    tab: Browser, pea: int, world: World, price_date: str, snapshot: str
) -> None:
    world.clock.advance(days=9)
    assert tab.login().status_code == 200
    call(tab, CONFIRM, pea, price_date=price_date)
    assert [point["date"] for point in saved(tab)["history"]] == ["2026-03-01", snapshot]


def test_names_are_normalised(tab: Browser, pea: int) -> None:
    call(tab, CONFIRM, pea, one_row("1", name="\u00a0Fonds\u202ffictif "))
    assert saved(tab)["lines"][0]["name"] == "Fonds fictif"


def test_negative_quantity_has_a_clear_message(tab: Browser, pea: int) -> None:
    plan = call(tab, PREVIEW, pea, one_row("1", quantity="-2"))
    assert any("négatives" in error for error in plan["rows"][0]["errors"])


def test_line_limit_counts_removed_lines(
    tab: Browser, pea: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(holdings, "MAX_LINES", 2)
    call(tab, CONFIRM, pea)
    other = f"{HEADER}\nAutre;ZZ0000000032;1;1;1;;;;\n"
    plan = call(tab, PREVIEW, pea, other)
    assert plan["valid"]
    body = {"investment_id": pea, "content": other}
    assert tab.post(CONFIRM, body).status_code == 422
    gone = [item["line_id"] for item in plan["absent"]]
    assert tab.post(CONFIRM, body | {"delete_line_ids": gone}).status_code == 200
