"""Backup download and in-process restore over HTTP. All data is fictitious."""

import base64
import fcntl
import os
import sqlite3
import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.exc import OperationalError

from foyer.backup import service
from foyer.db import migrate
from foyer.db.lock import LOCK_NAME
from foyer.services import backup, members
from tests.conftest import ALEX_PASSWORD, ORIGIN, Browser, World

PASSPHRASE = "fictitious-orbit-walnut-cellar-42"
VOLATILE = ("sessions", "login_attempts", "audit_log")


def data_of(world: World) -> list[str]:
    """Every row of every data table."""
    with closing(sqlite3.connect(world.settings.database_path)) as connection:
        return sorted(
            line
            for line in connection.iterdump()
            if not any(line.startswith(f'INSERT INTO "{table}"') for table in VOLATILE)
        )


def names_of(world: World) -> list[str]:
    with closing(sqlite3.connect(world.settings.database_path)) as connection:
        return [row[0] for row in connection.execute("SELECT name FROM members ORDER BY id")]


def export(tab: Browser, passphrase: str = PASSPHRASE, password: str = ALEX_PASSWORD) -> Any:
    return tab.post("/api/backup/export", {"password": password, "passphrase": passphrase})


def restore(
    tab: Browser, blob: bytes, *, password: str = ALEX_PASSWORD, passphrase: str = PASSPHRASE
) -> Any:
    body = {
        "password": password,
        "passphrase": passphrase,
        "content_base64": base64.b64encode(blob).decode(),
    }
    return tab.post("/api/backup/restore", body)


def rename_sam(tab: Browser, name: str) -> Any:
    sam = tab.get("/api/members").json()[1]["id"]
    return tab.patch(f"/api/members/{sam}", {"name": name})


def kept_copies(world: World) -> list[Path]:
    return sorted(world.settings.data_dir.glob(f"foyer.db{service.PRE_RESTORE_SUFFIX}*"))


def assert_clean(world: World) -> None:
    assert not list(world.settings.data_dir.glob(f"{service.WORK_PREFIX}*"))


def prepared(tab: Browser) -> bytes:
    """Log in, back up, then change the data."""
    assert tab.login().status_code == 200
    response = export(tab)
    assert response.status_code == 200
    assert rename_sam(tab, "Camille").status_code == 200
    return bytes(response.content)


def test_round_trip(world: World, browser: Browser) -> None:
    assert browser.login().status_code == 200
    original = data_of(world)
    response = export(browser)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/octet-stream"
    assert response.headers["content-disposition"] == (
        'attachment; filename="foyer-2026-03-01.foyerbak"'
    )
    assert response.headers["cache-control"] == "no-store"
    assert rename_sam(browser, "Camille").status_code == 200

    restored = restore(browser, response.content)
    assert restored.status_code == 204, restored.text
    assert 'foyer_session=""' in restored.headers["set-cookie"]
    assert data_of(world) == original
    assert browser.get("/api/auth/me").status_code == 401
    assert browser.login().status_code == 200
    assert rename_sam(browser, "Dominique").status_code == 200  # still writable

    live = world.settings.database_path
    [kept] = kept_copies(world)
    assert kept.stat().st_mode & 0o077 == 0
    assert live.stat().st_mode & 0o077 == 0
    with closing(sqlite3.connect(live)) as connection:
        actions = [row[0] for row in connection.execute("SELECT action FROM audit_log")]
    assert "backup.restored" in actions
    assert_clean(world)


def test_every_session_is_revoked(world: World) -> None:
    with world.browser() as tab:
        other = Browser(tab.client.__class__(tab.client.app, base_url=ORIGIN))
        assert other.login().status_code == 200
        blob = prepared(tab)
        assert restore(tab, blob).status_code == 204
        assert other.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize(
    ("change", "status", "field"),
    [
        ({"password": "wrong-password-value"}, 403, "body.password"),
        ({"passphrase": PASSPHRASE + "x"}, 422, "body.passphrase"),
        ({"content_base64": "%%%"}, 422, "body.content_base64"),
        ({"content_base64": base64.b64encode(b"junk" * 50).decode()}, 422, "body.content_base64"),
    ],
)
def test_refusals_leave_data_unchanged(
    world: World, browser: Browser, change: dict[str, str], status: int, field: str
) -> None:
    blob = prepared(browser)
    before = data_of(world)
    body = {
        "password": ALEX_PASSWORD,
        "passphrase": PASSPHRASE,
        "content_base64": base64.b64encode(blob).decode(),
    } | change
    response = browser.post("/api/backup/restore", body)
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["fields"] == [field]
    assert data_of(world) == before
    assert browser.get("/api/auth/me").status_code == 200
    assert_clean(world)


@pytest.mark.parametrize(
    "wrong", [{"password": "wrong-password-value"}, {"passphrase": PASSPHRASE + "x"}]
)
def test_failures_are_throttled(browser: Browser, wrong: dict[str, str]) -> None:
    blob = prepared(browser)
    statuses = [restore(browser, blob, **wrong).status_code for _ in range(6)]
    assert statuses[-1] == 429
    response = restore(browser, blob)
    assert response.status_code == 429
    assert "retry-after" in response.headers


@pytest.mark.parametrize("passphrase", ["short", "a" * 30])
def test_weak_passphrase(browser: Browser, passphrase: str) -> None:
    assert browser.login().status_code == 200
    response = export(browser, passphrase)
    assert response.status_code == 422
    assert response.json()["fields"] == ["body.passphrase"]


def test_demo_mode_is_refused(tmp_path: Path) -> None:
    from dataclasses import replace  # noqa: PLC0415

    from tests.conftest import build_world  # noqa: PLC0415

    world = build_world(tmp_path, household=False)
    world.settings = replace(world.settings, demo=True)
    with world.browser() as tab:
        assert tab.login("Nico", "demo-foyer-lapin-bleu").status_code == 200
        assert export(tab).status_code == 403
        assert restore(tab, b"x").status_code == 403


def test_csrf_is_required(browser: Browser) -> None:
    assert browser.login().status_code == 200
    browser.csrf = "forged"
    assert export(browser).status_code == 403
    assert restore(browser, b"x").status_code == 403


def test_too_large(browser: Browser, monkeypatch: pytest.MonkeyPatch) -> None:
    blob = prepared(browser)
    # Above the default limit, below the restore one: reaches the checks.
    assert restore(browser, b"x" * 100_000).status_code == 422
    headers = {"Content-Type": "application/json", "Content-Length": str(33 * 1024 * 1024)}
    assert browser.request("POST", "/api/backup/restore", headers=headers).status_code == 413
    monkeypatch.setattr(backup, "MAX_UPLOAD_BYTES", 100)
    assert restore(browser, blob).status_code == 413
    assert export(browser).status_code == 413


def _fail_swap(monkeypatch: pytest.MonkeyPatch, world: World) -> None:
    real = os.replace

    def replace(source: Any, target: Any) -> None:
        if Path(target) == world.settings.database_path and Path(source).name == "restored.db":
            raise OSError("disk full")
        real(source, target)

    monkeypatch.setattr(os, "replace", replace)


def _fail_reopen(monkeypatch: pytest.MonkeyPatch, world: World) -> None:
    real = migrate.upgrade
    live = str(world.settings.database_path)

    def upgrade(db_engine: Any, revision: str = "head") -> None:
        if db_engine.url.database == live:
            raise OperationalError("reopen", None, Exception("broken"))
        real(db_engine, revision)

    monkeypatch.setattr(migrate, "upgrade", upgrade)


@pytest.mark.parametrize("break_it", [_fail_swap, _fail_reopen])
def test_failure_midway_keeps_serving_the_old_data(
    world: World,
    browser: Browser,
    monkeypatch: pytest.MonkeyPatch,
    break_it: Callable[[pytest.MonkeyPatch, World], None],
) -> None:
    blob = prepared(browser)
    before = data_of(world)
    with monkeypatch.context() as patch:
        break_it(patch, world)
        response = restore(browser, blob)
    assert response.status_code == 500
    assert "inchangées" in response.json()["title"]
    assert data_of(world) == before
    assert browser.get("/api/auth/me").status_code == 200
    assert rename_sam(browser, "Dominique").status_code == 200
    assert_clean(world)


def test_another_process_holding_the_data_blocks_the_restore(
    world: World, browser: Browser
) -> None:
    blob = prepared(browser)
    fd = os.open(world.settings.data_dir / LOCK_NAME, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH)
        assert restore(browser, blob).status_code == 429
    finally:
        os.close(fd)
    assert names_of(world) == ["Alex", "Camille"]
    assert restore(browser, blob).status_code == 204


class Pause:
    """Stop a function at its entry until released."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, owner: Any, name: str) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        real = getattr(owner, name)

        def paused(*args: Any, **kwargs: Any) -> Any:
            self.entered.set()
            assert self.release.wait(10)
            return real(*args, **kwargs)

        monkeypatch.setattr(owner, name, paused)


def assert_waiting(future: Future[Any]) -> None:
    with pytest.raises(FutureTimeoutError):
        future.result(timeout=0.5)


def test_requests_wait_while_restoring(
    world: World, browser: Browser, monkeypatch: pytest.MonkeyPatch
) -> None:
    blob = prepared(browser)
    pause = Pause(monkeypatch, backup, "apply_restore")
    with ThreadPoolExecutor() as pool:
        restoring = pool.submit(restore, browser, blob)
        assert pause.entered.wait(10)
        writing = pool.submit(browser.patch, "/api/members/2", {"name": "Intrus"})
        assert_waiting(writing)
        assert browser.get("/health").status_code == 200
        pause.release.set()
        assert restoring.result(10).status_code == 204
        assert writing.result(10).status_code == 401
    assert names_of(world) == ["Alex", "Sam"]


def test_restore_waits_for_running_writes(
    world: World, browser: Browser, monkeypatch: pytest.MonkeyPatch
) -> None:
    blob = prepared(browser)
    pause = Pause(monkeypatch, members, "update_member")
    with ThreadPoolExecutor() as pool:
        writing = pool.submit(browser.patch, "/api/members/2", {"name": "Intrus"})
        assert pause.entered.wait(10)
        restoring = pool.submit(restore, browser, blob)
        assert_waiting(restoring)
        pause.release.set()
        assert writing.result(10).status_code == 200
        assert restoring.result(10).status_code == 204
    assert names_of(world) == ["Alex", "Sam"]
    [kept] = kept_copies(world)
    with closing(sqlite3.connect(kept)) as connection:
        assert ("Intrus",) in connection.execute("SELECT name FROM members").fetchall()


def test_restore_gives_up_if_a_request_never_ends(
    world: World, browser: Browser, monkeypatch: pytest.MonkeyPatch
) -> None:
    blob = prepared(browser)
    browser.client.app.state.gate.drain_timeout = 0.2  # type: ignore[attr-defined]
    pause = Pause(monkeypatch, members, "update_member")
    with ThreadPoolExecutor() as pool:
        writing = pool.submit(browser.patch, "/api/members/2", {"name": "Dominique"})
        assert pause.entered.wait(10)
        assert restore(browser, blob).status_code == 429
        pause.release.set()
        assert writing.result(10).status_code == 200
    assert names_of(world) == ["Alex", "Dominique"]
    assert_clean(world)
