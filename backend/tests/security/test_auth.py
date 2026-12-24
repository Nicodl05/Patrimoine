"""Login, throttling, sessions and audit."""

from collections.abc import Iterator
from contextlib import contextmanager
from http.cookies import SimpleCookie
from typing import Any

import pytest
from argon2 import PasswordHasher
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from foyer.db.models import AuditLog, AuthSession, LoginAttempt, Member
from tests.conftest import ALEX_PASSWORD, SAM_PASSWORD, Browser, World

INVALID = "Identifiants invalides"


@contextmanager
def database(world: World) -> Iterator[Session]:
    with world.maker() as maker, maker.begin() as db:
        yield db


def set_cookies(response: Any) -> SimpleCookie:
    jar = SimpleCookie()
    for header in response.headers.get_list("set-cookie"):
        jar.load(header)
    return jar


def test_login_returns_member_and_csrf_token(browser: Browser) -> None:
    response = browser.login()
    assert response.status_code == 200
    assert response.json() == {
        "member": {"id": 1, "name": "Alex", "color": "#2563eb"},
        "csrf_token": browser.csrf,
    }
    assert browser.get("/api/auth/me").json() == response.json()


def test_unknown_member_and_wrong_password_look_identical(browser: Browser) -> None:
    unknown = browser.login("Nobody", ALEX_PASSWORD)
    wrong = browser.login("Alex", "not-the-right-password")
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()
    assert unknown.json()["title"] == INVALID
    assert not set_cookies(unknown)


@pytest.mark.parametrize("name", ["alex", "ALEX", "  Alex ", "\uff21lex"])
def test_identifier_is_normalised(browser: Browser, name: str) -> None:
    assert browser.login(name).status_code == 200


@pytest.mark.parametrize("name", ["Alex", "Nobody"])
def test_login_throttling_grows_and_survives_restart(world: World, name: str) -> None:
    def attempt(tab: Browser, password: str = "wrong-password-value") -> Any:  # noqa: S107
        return tab.login(name, password)

    with world.browser() as tab:
        assert [attempt(tab).status_code for _ in range(5)] == [401] * 5
    with world.browser() as tab:
        blocked = attempt(tab, ALEX_PASSWORD)
        assert blocked.status_code == 429
        assert blocked.headers["retry-after"] == "1"
        world.clock.advance(seconds=1)
        assert attempt(tab).status_code == 401
        assert attempt(tab).headers["retry-after"] == "2"
        for failures in range(7, 20):
            world.clock.advance(minutes=16)
            assert attempt(tab).status_code == 401, failures
        assert attempt(tab).headers["retry-after"] == "900"


def test_success_resets_the_counter(browser: Browser, world: World) -> None:
    for _ in range(4):
        browser.login(password="wrong-password-value")
    assert browser.login().status_code == 200
    with database(world) as db:
        assert not db.scalar(select(func.count()).select_from(LoginAttempt))


def test_global_counter_limits_guessing_across_names(browser: Browser) -> None:
    for index in range(20):
        assert browser.login(f"ghost{index}").status_code == 401
    assert browser.login("another-ghost").status_code == 429


def test_typed_names_are_not_stored(browser: Browser, world: World) -> None:
    browser.login("typed-by-mistake")
    with database(world) as db:
        keys = list(db.scalars(select(LoginAttempt.key_hash)))
    assert keys
    assert not any("typed-by-mistake" in key for key in keys)


def test_password_is_rehashed_when_parameters_change(browser: Browser, world: World) -> None:
    weak = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash(ALEX_PASSWORD)
    with database(world) as db:
        db.execute(update(Member).where(Member.name == "Alex").values(password_hash=weak))
    assert browser.login().status_code == 200
    with database(world) as db:
        stored = db.scalar(select(Member.password_hash).where(Member.name == "Alex"))
    assert stored is not None
    assert "$m=65536,t=3,p=4$" in stored


def test_cookie_flags(browser: Browser) -> None:
    cookie = set_cookies(browser.login())["foyer_session"]
    assert cookie["path"] == "/"
    assert cookie["httponly"]
    assert cookie["samesite"].lower() == "strict"
    assert not cookie["secure"]
    assert not cookie["domain"]
    assert cookie["max-age"] == str(30 * 86400)
    assert set_cookies(browser.post("/api/auth/logout"))["foyer_session"]["max-age"] == "0"


def test_only_token_hashes_are_stored(browser: Browser, world: World) -> None:
    browser.login()
    with database(world) as db:
        stored = list(db.scalars(select(AuthSession.token_hash)))
    assert stored
    assert browser.client.cookies["foyer_session"] not in stored


def test_session_idle_timeout(browser: Browser, world: World) -> None:
    browser.login()
    world.clock.advance(hours=11, minutes=59)
    assert browser.get("/api/auth/me").status_code == 200
    world.clock.advance(hours=11, minutes=59)
    assert browser.get("/api/auth/me").status_code == 200
    world.clock.advance(hours=12)
    assert browser.get("/api/auth/me").status_code == 401


def test_session_absolute_lifetime_is_never_extended(browser: Browser, world: World) -> None:
    browser.login()
    for _ in range(65):
        world.clock.advance(hours=11)
        assert browser.get("/api/auth/me").status_code == 200
    world.clock.advance(hours=11)
    assert browser.get("/api/auth/me").status_code == 401


def test_last_seen_is_written_at_most_once_a_minute(browser: Browser, world: World) -> None:
    def last_seen() -> Any:
        with database(world) as db:
            return db.scalar(select(AuthSession.last_seen_at))

    browser.login()
    first = last_seen()
    world.clock.advance(seconds=59)
    browser.get("/api/auth/me")
    assert last_seen() == first
    world.clock.advance(seconds=1)
    browser.get("/api/auth/me")
    assert last_seen() > first


def test_login_rotates_the_session(browser: Browser) -> None:
    browser.login()
    old = browser.client.cookies["foyer_session"]
    browser.login()
    assert browser.client.cookies["foyer_session"] != old
    browser.client.cookies.clear()
    browser.client.cookies.set("foyer_session", old)
    assert browser.get("/api/auth/me").status_code == 401


def test_logout_invalidates_the_token(browser: Browser) -> None:
    browser.login()
    token = browser.client.cookies["foyer_session"]
    assert browser.post("/api/auth/logout").status_code == 204
    browser.client.cookies.set("foyer_session", token)
    assert browser.get("/api/auth/me").status_code == 401


def test_members_only_see_and_revoke_their_own_sessions(world: World) -> None:
    with world.browser() as sam, world.browser() as alex:
        sam.login("Sam", SAM_PASSWORD)
        alex.login()
        sam_session = sam.get("/api/auth/sessions").json()[0]["id"]
        listed = alex.get("/api/auth/sessions").json()
        assert [row["current"] for row in listed] == [True]
        assert listed[0]["id"] != sam_session
        assert alex.delete(f"/api/auth/sessions/{sam_session}").status_code == 404
        assert alex.delete("/api/auth/sessions/9999").status_code == 404
        assert sam.get("/api/auth/me").status_code == 200
        assert alex.delete(f"/api/auth/sessions/{listed[0]['id']}").status_code == 204
        assert alex.get("/api/auth/me").status_code == 401


def test_expired_sessions_are_purged_at_startup(world: World) -> None:
    with world.browser() as tab:
        tab.login()
    world.clock.advance(days=31)
    with world.browser():
        pass
    with database(world) as db:
        assert not db.scalar(select(func.count()).select_from(AuthSession))


def test_audit_log_records_auth_events_without_secrets(browser: Browser, world: World) -> None:
    browser.login()
    browser.post("/api/auth/logout")
    with database(world) as db:
        rows = db.scalars(select(AuditLog)).all()
        actions = {row.action for row in rows}
        assert {"member.created", "auth.login", "auth.logout"} <= actions
        assert all(row.before_json is None and row.after_json is None for row in rows)


def test_global_lock_spares_a_member_who_knows_the_password(browser: Browser) -> None:
    for index in range(20):
        browser.login(f"ghost{index}")
    # Same answer for a wrong password, whether the name exists or not.
    assert browser.login(password="wrong-password-value").status_code == 429
    assert browser.login("another-ghost").status_code == 429
    assert browser.login().status_code == 200


def test_failed_and_throttled_logins_are_audited_without_the_name(
    browser: Browser, world: World
) -> None:
    for _ in range(6):
        browser.login(password="wrong-password-value")
    browser.login("typed-by-mistake")
    with database(world) as db:
        rows = db.scalars(select(AuditLog).where(AuditLog.action.like("auth.login%"))).all()
    assert [(row.action, row.member_id) for row in rows] == [("auth.login_failed", 1)] * 5 + [
        ("auth.login_throttled", 1),
        ("auth.login_failed", None),
    ]
    assert all(row.before_json is None and row.after_json is None for row in rows)
