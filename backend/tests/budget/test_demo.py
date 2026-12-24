from dataclasses import replace

import pytest

from foyer.config import Settings
from foyer.services import demo, members
from foyer.services.context import AppContext
from tests.conftest import ALEX_PASSWORD, Browser, World


@pytest.mark.parametrize(
    ("value", "expected"), [(None, False), ("", False), ("0", False), ("1", True)]
)
def test_demo_setting(value: str | None, expected: bool) -> None:
    env = {"FOYER_DATA_DIR": "/nowhere"} | ({} if value is None else {"FOYER_DEMO": value})
    settings = Settings.from_env(env)
    assert settings.demo is expected
    assert settings.database_path.name == ("foyer-demo.db" if expected else "foyer.db")


def test_demo_setting_rejects_other_values() -> None:
    with pytest.raises(ValueError, match="FOYER_DEMO"):
        Settings.from_env({"FOYER_DEMO": "yes"})


def test_demo_never_touches_the_real_database(world: World) -> None:
    real = world.settings.database_path
    before = real.read_bytes()
    demo_world = World(replace(world.settings, demo=True), world.clock)
    for _ in range(2):  # seeding happens once
        with demo_world.browser() as tab:
            assert tab.get("/api/setup").json() == {"required": False, "demo": True}
            for member in demo.DEMO_MEMBERS:
                assert len(member.password) >= 12
                assert tab.login(member.name, member.password).status_code == 200
            data = tab.get("/api/budget").json()
    assert sum(len(box["lines"]) for box in data["boxes"]) == 31
    assert sum(bool(box["lines"]) for box in data["boxes"]) == 14
    assert data["household"]["remainder_cents"] > 0
    assert real.read_bytes() == before


def test_seed_refuses_the_real_database(world: World) -> None:
    with world.maker() as maker, pytest.raises(RuntimeError):
        demo.seed(AppContext(world.settings, maker, world.clock))


def test_demo_passwords_do_not_open_the_real_app(browser: Browser) -> None:
    member = demo.DEMO_MEMBERS[0]
    assert browser.login(member.name, member.password).status_code == 401


def test_import_is_disabled_in_demo(world: World) -> None:
    demo_world = World(replace(world.settings, demo=True), world.clock)
    with demo_world.browser() as tab:
        member = demo.DEMO_MEMBERS[0]
        assert tab.login(member.name, member.password).status_code == 200
        for step in ("preview", "confirm"):
            response = tab.post(f"/api/budget/import/{step}", {"content": "x"})
            assert response.status_code == 403
            assert "démonstration" in response.json()["title"]


def test_real_mode_refuses_demo_passwords(empty_world: World) -> None:
    with empty_world.maker() as maker:
        members.create_household(
            maker, demo.DEMO_MEMBERS, empty_world.clock, allow_public_passwords=True
        )
    with pytest.raises(RuntimeError, match="démonstration"), empty_world.browser():
        pass


def test_demo_passwords_cannot_be_chosen(browser: Browser) -> None:
    assert browser.login().status_code == 200
    body = {"current_password": ALEX_PASSWORD, "new_password": demo.DEMO_MEMBERS[0].password}
    assert browser.request("PUT", "/api/members/me/password", json=body).status_code == 422
