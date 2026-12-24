"""Failure paths and limits of backups over HTTP. All data is fictitious."""

import asyncio
import fcntl
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import anyio
import pytest
from starlette.types import Message, Receive

from foyer.api import backup as backup_api
from foyer.api import schemas
from foyer.api.gate import RestoreGate
from foyer.backup import database, service
from foyer.backup.errors import BackupError
from foyer.db import lock as lock_module
from foyer.services import backup
from tests.conftest import ORIGIN, Browser, World
from tests.security.test_backup_api import (
    PASSPHRASE,
    Pause,
    _fail_reopen,
    data_of,
    export,
    kept_copies,
    prepared,
    restore,
)


def test_cancelled_restore_waits_for_its_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    closed: list[bool] = []
    staged = SimpleNamespace(close=lambda: closed.append(True))
    monkeypatch.setattr(backup, "stage_restore", lambda *a, **k: staged)

    async def scenario() -> None:
        with monkeypatch.context() as patch:
            patch.setattr(backup, "apply_restore", lambda *a, **k: None)
            pause = Pause(patch, backup, "apply_restore")
            gate = RestoreGate()
            state = SimpleNamespace(gate=gate, engine=None, data_lock=None)
            request: Any = SimpleNamespace(app=SimpleNamespace(state=state))
            body = schemas.BackupRestoreRequest(password="x", passphrase="x", content_base64="x")
            principal: Any = SimpleNamespace(member_id=1)

            async def run() -> None:
                async with gate.shared():
                    await backup_api.restore_backup(
                        body,
                        request,
                        None,  # type: ignore[arg-type]
                        None,  # type: ignore[arg-type]
                        principal,
                    )

            task = asyncio.create_task(run())
            assert await asyncio.to_thread(pause.entered.wait, 10)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0.1)
            assert not task.done()
            assert gate._restoring
            assert not closed
            pause.release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert not gate._restoring
            assert closed

    asyncio.run(scenario())


def test_failed_rollback_is_reported_as_unknown(
    world: World,
    browser: Browser,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    blob = prepared(browser)
    real = os.replace

    def replace(source: Any, target: Any) -> None:
        if service.PRE_RESTORE_SUFFIX in Path(source).name:
            raise OSError("disk error")  # the rollback fails
        real(source, target)

    with monkeypatch.context() as patch:
        _fail_reopen(patch, world)
        patch.setattr(os, "replace", replace)
        response = restore(browser, blob)
    assert response.status_code == 500
    assert "inchangées" not in response.json()["title"]
    assert "confirmé" in response.json()["title"]
    assert any(record.levelname == "CRITICAL" for record in caplog.records)


def test_rollback_moves_the_copy_back(world: World, tmp_path: Path) -> None:
    target = tmp_path / "copy.foyerbak"
    service.export_backup(world.settings, target, PASSPHRASE, world.clock)
    before = data_of(world)
    staged = service.StagedRestore(
        world.settings,
        *service.open_backup(target.read_bytes(), PASSPHRASE, demo=False),
    )

    def fail() -> None:
        raise OSError("cannot reopen")

    with pytest.raises(OSError, match="cannot reopen"):
        staged.install(fail)
    staged.close()
    assert data_of(world) == before
    assert not kept_copies(world)


def test_locked_database_is_not_taken_for_a_damaged_one(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def locked(source: Path, destination: Path) -> None:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(database, "snapshot", locked)
    with pytest.raises(sqlite3.OperationalError):
        service._keep_previous(world.settings.database_path, tmp_path)
    assert not kept_copies(world)


def test_file_size_is_checked_before_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "big.foyerbak"
    source.write_bytes(b"x" * 101)
    monkeypatch.setattr(service, "MAX_BACKUP_BYTES", 100)
    monkeypatch.setattr(Path, "open", lambda *a, **k: pytest.fail("the file was read"))
    with pytest.raises(BackupError, match="too large"):
        service._read_backup(source, PASSPHRASE, demo=False)


def test_lock_that_cannot_be_shared_again_stops_the_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lock_module, "_RETRY_SECONDS", 0)
    monkeypatch.setattr(os, "_exit", lambda code: (_ for _ in ()).throw(SystemExit(code)))
    real = fcntl.flock

    def flock(fd: int, operation: int) -> None:
        if operation & fcntl.LOCK_SH:
            assert operation & fcntl.LOCK_NB, "a blocking call would deadlock"
            raise BlockingIOError
        real(fd, operation)

    with lock_module.data_lock(tmp_path, exclusive=True) as held:
        monkeypatch.setattr(fcntl, "flock", flock)
        with pytest.raises(SystemExit), held.exclusive():
            pass


def _post_restore(app: Any, receive: Receive, cookie: str = "") -> int:
    """Call the app with a body that the test controls; return the status."""
    sent: list[Message] = []
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/backup/restore",
        "raw_path": b"/api/backup/restore",
        "query_string": b"",
        "root_path": "",
        "scheme": "http",
        "server": ("localhost", 8000),
        "headers": [
            (b"host", b"localhost:8000"),
            (b"origin", ORIGIN.encode()),
            (b"content-type", b"application/json"),
            (b"content-length", b"20000000"),
            (b"cookie", cookie.encode()),
        ],
    }

    async def send(message: Message) -> None:
        sent.append(message)

    async def call() -> None:
        await app(scope, receive, send)

    asyncio.run(call())
    return int(sent[0]["status"])


def test_upload_needs_a_session_before_the_body_is_read(browser: Browser) -> None:
    async def receive() -> Message:
        raise AssertionError("the body was read")

    assert _post_restore(browser.client.app, receive) == 401


def test_upload_has_a_deadline(browser: Browser) -> None:
    assert browser.login().status_code == 200
    app: Any = browser.client.app
    app.state.upload_guard.read_timeout = 0.1

    async def receive() -> Message:
        await asyncio.sleep(10)  # a client that stops sending
        raise AssertionError("no deadline")

    cookie = f"foyer_session={browser.client.cookies['foyer_session']}"
    assert _post_restore(app, receive, cookie) == 408
    assert not app.state.upload_guard.busy


def test_one_upload_at_a_time(browser: Browser) -> None:
    blob = prepared(browser)
    guard = browser.client.app.state.upload_guard  # type: ignore[attr-defined]
    guard.busy = True
    response = restore(browser, blob)
    assert response.status_code == 429
    assert response.headers["retry-after"] == "5"
    guard.busy = False
    assert restore(browser, blob).status_code == 204
    assert not guard.busy


def test_export_needs_the_password_and_is_throttled(world: World, browser: Browser) -> None:
    assert browser.login().status_code == 200
    assert browser.post("/api/backup/export", {"passphrase": PASSPHRASE}).status_code == 422
    refused = export(browser, password="wrong-password-value")
    assert refused.status_code == 403
    assert refused.json()["fields"] == ["body.password"]
    assert [export(browser).status_code for _ in range(6)] == [200] * 5 + [429]
    world.clock.advance(hours=1)
    assert export(browser).status_code == 200


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE investments SET value_cents = 12.5",
        "UPDATE investments SET value_cents = -1",
        "UPDATE investments SET type = 'lottery'",
        "UPDATE investments SET type = 'livret_jeune'",
        "UPDATE investments SET zones = '{\"mars\": 1}'",
        "UPDATE investments SET asset_classes = '{\"cash\": 20000}'",
        "UPDATE members SET is_active = 7",
        "UPDATE members SET created_at = 'yesterday'",
    ],
)
def test_unacceptable_values_are_refused(world: World, tmp_path: Path, statement: str) -> None:
    with closing(sqlite3.connect(world.settings.database_path)) as connection, connection:
        connection.execute(
            "INSERT INTO investments (name, type, value_cents, monthly_contribution_cents, note)"
            " VALUES ('x', 'pea', 0, 0, '')"
        )
        connection.execute(statement)
    target = tmp_path / "forged.foyerbak"
    service.export_backup(world.settings, target, PASSPHRASE, world.clock)
    with pytest.raises(BackupError, match="unacceptable value"):
        service.verify_backup(world.settings, target, PASSPHRASE)


def test_pre_restore_copy_holds_no_session(world: World, browser: Browser) -> None:
    blob = prepared(browser)
    assert restore(browser, blob).status_code == 204
    [kept] = kept_copies(world)
    with closing(sqlite3.connect(kept)) as connection:
        for table in database.PURGED_TABLES:
            assert connection.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)  # noqa: S608


def test_startup_removes_leftovers(world: World) -> None:
    data = world.settings.data_dir
    work = data / f"{service.WORK_PREFIX}crashed"
    work.mkdir()
    old = data / f"foyer.db{service.PRE_RESTORE_SUFFIX}-old"
    recent = data / f"foyer.db{service.PRE_RESTORE_SUFFIX}-recent"
    old.write_bytes(b"x")
    recent.write_bytes(b"x")
    then = time.time() - service.PRE_RESTORE_RETENTION_SECONDS - 60
    os.utime(old, (then, then))
    with world.browser():
        pass
    assert not work.exists()
    assert not old.exists()
    assert recent.exists()


def test_refusals_are_declared_in_openapi(browser: Browser) -> None:
    paths = browser.client.app.openapi()["paths"]  # type: ignore[attr-defined]
    for route in ("export", "restore"):
        assert {"403", "413", "429"} <= set(paths[f"/api/backup/{route}"]["post"]["responses"])


@pytest.mark.parametrize("exclusive", [False, True])
def test_cancelled_request_still_leaves_the_gate(exclusive: bool) -> None:
    async def scenario() -> None:
        gate = RestoreGate()
        inside = asyncio.Event()

        async def request(scope: anyio.CancelScope) -> None:
            with scope:
                async with gate.shared():
                    if exclusive:
                        async with gate.exclusive():
                            inside.set()
                            await asyncio.sleep(10)
                    else:
                        inside.set()
                        await asyncio.sleep(10)

        scope = anyio.CancelScope()
        task = asyncio.create_task(request(scope))
        await inside.wait()
        async with gate._changed:  # contended: the cleanup has to wait for the lock
            scope.cancel()
            await asyncio.sleep(0.05)
        await task
        assert gate._active == 0
        assert not gate._restoring

    asyncio.run(scenario())


@pytest.mark.parametrize("step", ["_fsync_dir", "_checkpoint"])
def test_failure_before_the_swap_leaves_no_copy(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    target = tmp_path / "copy.foyerbak"
    service.export_backup(world.settings, target, PASSPHRASE, world.clock)
    before = data_of(world)

    def fail(path: Path) -> None:
        raise OSError("disk error")

    staged = service.StagedRestore(
        world.settings,
        *service.open_backup(target.read_bytes(), PASSPHRASE, demo=False),
    )
    with monkeypatch.context() as patch:
        patch.setattr(service, step, fail)
        with pytest.raises(OSError, match="disk error"):
            staged.install(lambda: None)
    staged.close()
    assert not kept_copies(world)
    assert data_of(world) == before


def test_only_the_newest_pre_restore_copies_are_kept(world: World, tmp_path: Path) -> None:
    target = tmp_path / "copy.foyerbak"
    service.export_backup(world.settings, target, PASSPHRASE, world.clock)
    data = world.settings.data_dir
    prefix = f"{world.settings.database_path.name}{service.PRE_RESTORE_SUFFIX}"
    old = [data / f"{prefix}-2000010{day}T000000000000Z" for day in range(1, 5)]
    for path in old:
        path.write_bytes(b"x")
    wal = old[0].with_name(old[0].name + "-wal")
    wal.write_bytes(b"x")

    service.restore_backup(world.settings, target, PASSPHRASE)

    remaining = set(data.glob(f"{prefix}-*"))
    assert len(remaining) == service.PRE_RESTORE_MAX_COPIES
    assert set(old[2:]) <= remaining
    assert not wal.exists()
