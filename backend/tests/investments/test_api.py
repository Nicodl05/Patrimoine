from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select

from foyer.backup import database, service
from foyer.backup.errors import BackupError
from foyer.db.models import InvestmentSnapshot
from foyer.services import demo
from tests.conftest import Browser, World

ALEX, SAM = 1, 2
PASSPHRASE = "plum-anchor-violin-meadow-cobalt"
URL = "/api/investments"


@pytest.fixture
def tab(browser: Browser) -> Iterator[Browser]:
    assert browser.login().status_code == 200
    yield browser


def add(tab: Browser, value: int, **over: Any) -> int:
    body = {"name": "Placement", "type": "livret", "value_cents": value} | over
    response = tab.post(URL, body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def read(tab: Browser) -> dict[str, Any]:
    response = tab.get(URL)
    assert response.status_code == 200
    return response.json()


def history(data: dict[str, Any], index: int = 0) -> list[tuple[str, int]]:
    return [(p["date"], p["value_cents"]) for p in data["investments"][index]["history"]]


def test_empty_at_start(tab: Browser) -> None:
    data = read(tab)
    assert data["investments"] == data["by_type"] == data["evolution"] == []
    assert data["total_value_cents"] == 0


def test_summary(tab: Browser) -> None:
    add(tab, 100_001, monthly_contribution_cents=5_001)
    add(tab, 300_000, type="pea", owner_id=SAM)
    data = read(tab)
    assert data["total_value_cents"] == 400_001
    assert data["total_monthly_contribution_cents"] == 5_001
    assert [(t["type"], t["value_cents"]) for t in data["by_type"]] == [
        ("pea", 300_000),
        ("livret", 100_001),
    ]
    assert [(o["owner_id"], o["value_cents"]) for o in data["by_owner"]] == [
        (ALEX, 0),
        (SAM, 300_000),
        (None, 100_001),
    ]
    assert [m["value_cents"] for m in data["member_totals"]] == [50_001, 350_000]
    assert [m["monthly_contribution_cents"] for m in data["member_totals"]] == [2_501, 2_500]
    assert data["evolution"] == [{"month": "2026-03", "total_cents": 400_001}]


def test_history_keeps_one_value_per_day(tab: Browser, world: World) -> None:
    item = add(tab, 100)
    tab.patch(f"{URL}/{item}", {"value_cents": 200})
    assert history(read(tab)) == [("2026-03-01", 200)]
    world.clock.advance(days=40)
    assert tab.login().status_code == 200  # the session has expired
    tab.patch(f"{URL}/{item}", {"note": "inchangé"})
    assert len(history(read(tab))) == 1
    tab.patch(f"{URL}/{item}", {"value_cents": 500})
    data = read(tab)
    assert history(data) == [("2026-03-01", 200), ("2026-04-10", 500)]
    assert [p["total_cents"] for p in data["evolution"]] == [200, 500]


def test_day_is_the_household_one(tab: Browser, world: World) -> None:
    world.clock.now = datetime(2026, 3, 1, 23, 30, tzinfo=UTC)
    add(tab, 100)
    assert history(read(tab)) == [("2026-03-02", 100)]


def test_value_follows_the_latest_snapshot(tab: Browser) -> None:
    item = add(tab, 100)
    past = f"{URL}/{item}/snapshots/2026-01-15"
    assert tab.put(past, {"value_cents": 70}).status_code == 200
    data = read(tab)
    assert data["total_value_cents"] == 100
    assert [p["total_cents"] for p in data["evolution"]] == [70, 70, 100]
    tab.put(f"{URL}/{item}/snapshots/2026-03-01", {"value_cents": 110})
    assert read(tab)["total_value_cents"] == 110
    tab.delete(f"{URL}/{item}/snapshots/2026-03-01")
    assert read(tab)["total_value_cents"] == 70
    assert tab.delete(past).status_code == 409
    assert tab.delete(f"{URL}/{item}/snapshots/2026-02-02").status_code == 404


@pytest.mark.parametrize("day", ["2026-03-02", "1999-12-31", "nope"])
def test_snapshot_date_is_checked(tab: Browser, day: str) -> None:
    item = add(tab, 100)
    assert tab.put(f"{URL}/{item}/snapshots/{day}", {"value_cents": 1}).status_code == 422


@pytest.mark.parametrize(
    "over",
    [
        {"value_cents": -1},
        {"value_cents": 1.5},
        {"value_cents": "100"},
        {"monthly_contribution_cents": -1},
        {"type": "actions"},
        {"name": "  "},
        {"owner_id": 99},
        {"note": "x" * 501},
        {"extra": 1},
    ],
)
def test_invalid_input(tab: Browser, over: dict[str, Any]) -> None:
    body = {"name": "P", "type": "pea", "value_cents": 1} | over
    assert tab.post(URL, body).status_code == 422
    assert read(tab)["investments"] == []


def test_patch_is_partial(tab: Browser) -> None:
    item = add(tab, 100, owner_id=ALEX, note="n", monthly_contribution_cents=5)
    assert tab.patch(f"{URL}/{item}", {"owner_id": None}).status_code == 200
    saved = read(tab)["investments"][0]
    assert (saved["owner_id"], saved["note"], saved["monthly_contribution_cents"]) == (None, "n", 5)
    assert tab.patch(f"{URL}/{item}", {"name": None}).status_code == 422
    assert tab.patch(f"{URL}/999", {"name": "x"}).status_code == 404


def test_writes_need_the_csrf_token(tab: Browser) -> None:
    body = {"name": "P", "type": "pea", "value_cents": 1}
    assert tab.post(URL, body, headers={"X-CSRF-Token": "wrong"}).status_code == 403


def test_delete_undo_and_purge(tab: Browser, world: World) -> None:
    item = add(tab, 100)
    gone = tab.delete(f"{URL}/{item}").json()["portfolio"]
    assert gone["investments"] == gone["evolution"] == []
    assert tab.patch(f"{URL}/{item}", {"name": "x"}).status_code == 404
    assert tab.post(f"{URL}/{item}/restore").json()["portfolio"]["total_value_cents"] == 100
    tab.delete(f"{URL}/{item}")
    world.clock.advance(hours=25)
    with world.browser() as later:  # purge at startup
        assert later.login().status_code == 200
        assert later.post(f"{URL}/{item}/restore").status_code == 404
    with world.maker() as maker, maker() as db:
        assert db.scalar(select(func.count()).select_from(InvestmentSnapshot)) == 0


def test_demo_has_history(world: World) -> None:
    demo_world = World(replace(world.settings, demo=True), world.clock)
    for _ in range(2):
        with demo_world.browser() as tab:
            member = demo.DEMO_MEMBERS[0]
            assert tab.login(member.name, member.password).status_code == 200
            data = read(tab)
    assert len(data["investments"]) == 7
    assert len(data["evolution"]) == 6
    assert data["evolution"][-1]["total_cents"] == data["total_value_cents"]


def test_backup_covers_investments(tab: Browser, world: World, tmp_path: Path) -> None:
    add(tab, 100)
    target = tmp_path / "save.foyerbak"
    manifest = service.export_backup(world.settings, target, PASSPHRASE, world.clock)
    assert manifest.counts["investments"] == manifest.counts["investment_snapshots"] == 1
    service.verify_backup(world.settings, target, PASSPHRASE)


@pytest.mark.parametrize("table", ["investments", "investment_snapshots"])
def test_altered_investment_schema_is_refused(world: World, tmp_path: Path, table: str) -> None:
    with database.connect(world.settings.database_path) as connection:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN extra TEXT")
    with pytest.raises(BackupError, match="schema"):
        database.check(world.settings.database_path, tmp_path)


def test_allocations_are_saved_and_summed(tab: Browser) -> None:
    item = add(tab, 1_000, zones={"france": 2_500, "usa": 0}, asset_classes={"equity": 10_000})
    add(tab, 3_000, type="scpi", owner_id=SAM)
    data = read(tab)
    first, scpi = data["investments"]
    assert (first["zones"], first["asset_classes"]) == ({"france": 2_500}, {"equity": 10_000})
    assert (scpi["zones"], scpi["asset_classes"]) == ({}, {"real_estate": 10_000})
    assert [(s["zone"], s["value_cents"], s["share_bp"]) for s in data["by_zone"]] == [
        ("france", 250, 625),
        ("unassigned", 3_750, 9_375),
    ]
    assert [(s["asset_class"], s["value_cents"]) for s in data["by_asset_class"]] == [
        ("equity", 1_000),
        ("real_estate", 3_000),
    ]
    assert data["member_totals"][1]["by_asset_class"][1]["value_cents"] == 3_000
    tab.patch(f"{URL}/{item}", {"zones": {"emerging": 10_000}})
    saved = read(tab)["investments"][0]
    assert (saved["zones"], saved["asset_classes"]) == ({"emerging": 10_000}, {"equity": 10_000})


def test_scpi_default_can_be_overridden(tab: Browser) -> None:
    add(tab, 0, type="scpi", asset_classes={})
    data = read(tab)
    assert data["investments"][0]["asset_classes"] == {}
    assert data["by_zone"] == data["by_asset_class"] == []


@pytest.mark.parametrize(
    "over",
    [
        {"zones": {"france": 6_000, "usa": 4_001}},
        {"asset_classes": {"cash": 10_001}},
        {"asset_classes": {"cash": -1}},
        {"asset_classes": {"cash": 0.5}},
        {"zones": {"mars": 1}},
    ],
)
def test_invalid_allocation(tab: Browser, over: dict[str, Any]) -> None:
    body = {"name": "P", "type": "pea", "value_cents": 1} | over
    assert tab.post(URL, body).status_code == 422
    item = add(tab, 1)
    assert tab.patch(f"{URL}/{item}", over).status_code == 422
    assert tab.patch(f"{URL}/{item}", {"zones": None}).status_code == 422
