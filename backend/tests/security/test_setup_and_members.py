"""First launch and member settings."""

import threading
from typing import Any

import pytest
from sqlalchemy import select

from foyer.auth import passwords
from foyer.db.models import Member
from foyer.services import members
from foyer.services.errors import ConflictError, InvalidInputError
from tests.conftest import ALEX_PASSWORD, SAM_PASSWORD, Browser, World

NEW_PASSWORD = "brand-new-passphrase-0042"
ALEX = {"name": "Alex", "color": "#2563eb", "password": ALEX_PASSWORD}
SAM = {"name": "Sam", "color": "#DC2626", "password": SAM_PASSWORD}
PASSWORD_URL = "/api/members/me/password"


def names(world: World) -> list[str]:
    with world.maker() as maker:
        return [member.name for member in members.list_members(maker)]


def test_first_launch_creates_two_members_then_closes(empty_world: World) -> None:
    with empty_world.browser() as tab:
        assert tab.get("/api/setup").json() == {"required": True, "demo": False}
        assert tab.login().status_code == 401
        done = tab.post("/api/setup", {"members": [ALEX, SAM]})
        assert done.status_code == 201
        assert done.json() == [
            {"id": 1, "name": "Alex", "color": "#2563eb"},
            {"id": 2, "name": "Sam", "color": "#dc2626"},
        ]
        assert "set-cookie" not in done.headers
        assert tab.get("/api/setup").json() == {"required": False, "demo": False}
        again = tab.post("/api/setup", {"members": [ALEX | {"name": "Zoe"}, SAM]})
        assert again.status_code == 409
        assert again.json()["title"] == "Le premier lancement est déjà effectué"
        assert tab.login("Sam", SAM_PASSWORD).status_code == 200
    with empty_world.maker() as maker, maker() as db:
        stored = list(db.scalars(select(Member.password_hash)))
    assert len(stored) == 2
    assert all(value.startswith("$argon2id$") for value in stored)


@pytest.mark.parametrize("count", [0, 1, 3])
def test_setup_needs_exactly_two_members(empty_world: World, count: int) -> None:
    body = {"members": [ALEX | {"name": f"Alex{index}"} for index in range(count)]}
    with empty_world.browser() as tab:
        assert tab.post("/api/setup", body).status_code == 422
    assert names(empty_world) == []


@pytest.mark.parametrize(
    ("second", "field", "title"),
    [
        ({"name": "  "}, "name", "prénom"),
        ({"name": "x" * 51}, "name", "prénom"),
        ({"name": "ALEX"}, "name", "différents"),
        ({"color": "red"}, "color", "#RRGGBB"),
        ({"password": "eleven-char"}, "password", "entre 12 et"),
        ({"password": "i-am-sam-the-second"}, "password", "prénom"),
    ],
)
def test_invalid_setup_creates_nothing(
    empty_world: World, second: dict[str, str], field: str, title: str
) -> None:
    with empty_world.browser() as tab:
        response = tab.post("/api/setup", {"members": [ALEX, SAM | second]})
    assert response.status_code == 422
    assert title in response.json()["title"]
    assert response.json()["fields"] == [f"body.members.1.{field}"]
    assert SAM_PASSWORD not in response.text
    assert names(empty_world) == []


def test_setup_needs_an_allowed_origin(empty_world: World) -> None:
    with empty_world.browser() as tab:
        response = tab.post(
            "/api/setup", {"members": [ALEX, SAM]}, headers={"Origin": "http://evil.example"}
        )
    assert response.status_code == 403
    assert names(empty_world) == []


def test_concurrent_setups_create_one_household(
    empty_world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Both requests pass the early check before either one writes.
    barrier = threading.Barrier(2, timeout=10)
    real_hash = passwords.hash_password

    def slow_hash(password: str) -> str:
        value = real_hash(password)
        barrier.wait()
        return value

    monkeypatch.setattr(passwords, "hash_password", slow_hash)
    outcomes: list[str] = []

    def run(prefix: str) -> None:
        new = [
            members.NewMember(f"{prefix}{name}", "#000000", ALEX_PASSWORD) for name in ("A", "B")
        ]
        with empty_world.maker() as maker:
            try:
                members.create_household(maker, new)
                outcomes.append("created")
            except ConflictError:
                outcomes.append("closed")

    threads = [threading.Thread(target=run, args=(prefix,)) for prefix in ("x", "y")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(outcomes) == ["closed", "created"]
    assert len(names(empty_world)) == 2


def test_service_refuses_another_household_size(empty_world: World) -> None:
    with empty_world.maker() as maker, pytest.raises(InvalidInputError, match="deux membres"):
        members.create_household(maker, [members.NewMember("Alex", "#000000", ALEX_PASSWORD)])


def test_list_and_update_members(browser: Browser) -> None:
    browser.login()
    assert [row["name"] for row in browser.get("/api/members").json()] == ["Alex", "Sam"]
    changed = browser.patch("/api/members/2", {"name": " Camille ", "color": "#00AA00"})
    assert changed.status_code == 200
    assert changed.json() == {"id": 2, "name": "Camille", "color": "#00aa00"}
    assert browser.patch("/api/members/1", {"color": "#111111"}).json()["name"] == "Alex"
    assert browser.get("/api/auth/me").json()["member"]["color"] == "#111111"
    assert browser.login("camille", SAM_PASSWORD).status_code == 200


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [
        ("/api/members/2", {"name": "alex"}, 409),
        ("/api/members/2", {"name": ""}, 422),
        ("/api/members/2", {"color": "blue"}, 422),
        ("/api/members/2", {"password": NEW_PASSWORD}, 422),
        ("/api/members/99", {"color": "#000000"}, 404),
    ],
)
def test_update_errors(browser: Browser, path: str, body: dict[str, Any], status: int) -> None:
    browser.login()
    assert browser.patch(path, body).status_code == status
    assert browser.get("/api/members").json()[1] == {"id": 2, "name": "Sam", "color": "#dc2626"}


def test_change_password_rotates_and_revokes_other_sessions(world: World) -> None:
    with world.browser() as phone, world.browser() as laptop:
        phone.login()
        laptop.login()
        old_token = laptop.client.cookies["foyer_session"]
        done = laptop.put(
            PASSWORD_URL, {"current_password": ALEX_PASSWORD, "new_password": NEW_PASSWORD}
        )
        assert done.status_code == 200
        assert done.json()["member"]["name"] == "Alex"
        assert laptop.client.cookies["foyer_session"] != old_token
        assert laptop.post("/api/auth/logout").status_code == 204  # new CSRF token works
        assert phone.get("/api/auth/me").status_code == 401
        assert phone.login().status_code == 401
        assert phone.login(password=NEW_PASSWORD).status_code == 200


def test_change_password_errors(browser: Browser) -> None:
    browser.login()
    wrong = {"current_password": "wrong-password-value", "new_password": NEW_PASSWORD}
    response = browser.put(PASSWORD_URL, wrong)
    assert response.status_code == 403
    assert response.json()["title"] == "Mot de passe actuel incorrect"
    weak = browser.put(
        PASSWORD_URL, {"current_password": ALEX_PASSWORD, "new_password": "eleven-char"}
    )
    assert weak.status_code == 422
    assert weak.json()["fields"] == ["body.new_password"]
    assert browser.get("/api/auth/me").status_code == 200


def test_change_password_is_throttled(browser: Browser) -> None:
    browser.login()
    body = {"current_password": "wrong-password-value", "new_password": NEW_PASSWORD}
    statuses = [browser.put(PASSWORD_URL, body).status_code for _ in range(6)]
    assert statuses == [403] * 5 + [429]
