from pathlib import Path

from foyer.backup import database, service
from tests.conftest import ALEX_PASSWORD, Browser, World

NAMES = ["Assurance-vie", "PEA", "CTO", "SCPI"]
SETUP = {
    "members": [
        {"name": "Alex", "color": "#2563eb", "password": ALEX_PASSWORD},
        {"name": "Sam", "color": "#dc2626", "password": "lantern-orchid-quarry-vessel-91"},
    ]
}


def _old_household(path: Path, *, with_investment: bool) -> None:
    database.upgrade(path, "0004")
    with database.connect(path) as connection:
        connection.execute(
            "INSERT INTO members (created_at, updated_at, version, name, name_key, color,"
            " password_hash, is_active) VALUES ('2026-01-01', '2026-01-01', 1, 'Alex', 'alex',"
            " '#000000', 'x', 1)"
        )
        if with_investment:
            connection.execute(
                "INSERT INTO investments (name, type, value_cents, monthly_contribution_cents,"
                " note, deleted_at) VALUES ('Ancien', 'pea', 5, 0, '', '2026-01-02')"
            )


def _names(path: Path) -> list[str]:
    with database.connect(path) as connection:
        return [row[0] for row in connection.execute("SELECT name FROM investments ORDER BY id")]


def test_first_setup_creates_placeholders_once(empty_world: World) -> None:
    with empty_world.browser() as tab:
        assert tab.post("/api/setup", SETUP).status_code == 201
        assert tab.login().status_code == 200
        data = tab.get("/api/investments").json()
        assert [item["name"] for item in data["investments"]] == NAMES
        assert {item["owner_id"] for item in data["investments"]} == {None}
        assert data["investments"][3]["asset_classes"] == {"real_estate": 10_000}
        assert data["total_value_cents"] == 0
        assert data["by_zone"] == data["by_asset_class"] == []
        assert data["evolution"] == [{"month": "2026-03", "total_cents": 0}]
        for item in data["investments"]:
            assert tab.delete(f"/api/investments/{item['id']}").status_code == 200
    with empty_world.browser() as tab:
        assert tab.login().status_code == 200
        assert tab.get("/api/investments").json()["investments"] == []


def test_existing_household_without_investment_gets_them(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    _old_household(path, with_investment=False)
    database.upgrade(path)
    database.upgrade(path)
    assert _names(path) == NAMES
    database.check(path, tmp_path)


def test_existing_investments_are_left_alone(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    _old_household(path, with_investment=True)
    database.upgrade(path)
    assert _names(path) == ["Ancien"]


def test_backup_round_trip_keeps_allocations(
    browser: Browser, world: World, tmp_path: Path
) -> None:
    assert browser.login().status_code == 200
    body = {"name": "P", "type": "scpi", "value_cents": 9, "zones": {"usa": 10}}
    assert browser.post("/api/investments", body).status_code == 201
    target = tmp_path / "save.foyerbak"
    passphrase = "plum-anchor-violin-meadow-cobalt"
    service.export_backup(world.settings, target, passphrase, world.clock)
    service.verify_backup(world.settings, target, passphrase)
    assert _names(world.settings.database_path) == ["P"]
