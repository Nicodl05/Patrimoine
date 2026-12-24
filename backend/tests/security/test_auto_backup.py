"""Automatic daily backups. All data and secrets are fictitious."""

import base64
import logging
import stat
import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from foyer.backup import service
from foyer.config import Settings
from foyer.db.lock import data_lock
from foyer.services.auto_backup import AutoBackup
from foyer.services.context import AppContext
from tests.conftest import ALEX_PASSWORD, World, build_world

PASSPHRASE = "fictitious-orbit-walnut-cellar-42"


def configured(world: World, root: Path, passphrase: str | None = PASSPHRASE) -> World:
    secret = root / "secrets" / "backup-passphrase"
    secret.parent.mkdir()
    if passphrase is not None:
        secret.write_text(passphrase + "\n", encoding="utf-8")
    folder = root / "backups"
    folder.mkdir()
    settings = replace(world.settings, backup_dir=folder, backup_passphrase_file=secret)
    return World(settings, world.clock)


@pytest.fixture
def ready(world: World, tmp_path: Path) -> World:
    return configured(world, tmp_path)


@pytest.fixture
def automatic(ready: World) -> Iterator[AutoBackup]:
    with ready.maker() as maker:
        yield AutoBackup(AppContext(ready.settings, maker, ready.clock))


def folder_of(world: World) -> Path:
    assert world.settings.backup_dir is not None
    return world.settings.backup_dir


def names(world: World) -> list[str]:
    return sorted(path.name for path in folder_of(world).iterdir())


def test_writes_a_private_restorable_backup(
    ready: World, automatic: AutoBackup, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    assert automatic.run_if_due()
    assert names(ready) == ["foyer-auto-20260301T120000Z.foyerbak"]
    target = folder_of(ready) / names(ready)[0]
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert service.verify_backup(ready.settings, target, PASSPHRASE).counts["members"] == 2
    status = automatic.status()
    assert (status.enabled, status.reason, status.last_error) == (True, None, None)
    assert status.last_success_at == ready.clock.now
    assert PASSPHRASE not in caplog.text


def test_only_one_backup_per_day(ready: World, automatic: AutoBackup) -> None:
    assert automatic.run_if_due()
    ready.clock.advance(hours=23, minutes=59)
    assert not automatic.run_if_due()
    ready.clock.advance(minutes=1)
    assert automatic.run_if_due()
    assert len(names(ready)) == 2


def test_retention_only_removes_old_own_files(ready: World, automatic: AutoBackup) -> None:
    assert automatic.run_if_due()
    old = names(ready)[0]
    folder = folder_of(ready)
    blob = (folder / old).read_bytes()
    others = [
        "foyer-2020-01-01.foyerbak",
        "foyer-auto-20200101T000000Z.foyerbak.copy",
        "foyer-auto-20200101T000000Z.foyerbak",  # own name, but not a backup
        "notes.txt",
    ]
    for name in others[:2] + others[3:]:
        (folder / name).write_bytes(blob)
    (folder / others[2]).write_text("not a backup")
    recent = [f"foyer-auto-202602{day:02}T120000Z.foyerbak" for day in range(1, 7)]
    for name in recent:
        (folder / name).write_bytes(blob)
    ready.clock.advance(days=60)
    assert automatic.run_if_due()
    # 8 backups, all older than the retention but the new one: only the oldest goes.
    kept = [*recent[1:], old, "foyer-auto-20260430T120000Z.foyerbak"]
    assert names(ready) == sorted([*others, *kept])


def test_a_clock_set_far_ahead_keeps_the_history(ready: World, automatic: AutoBackup) -> None:
    for _ in range(10):
        assert automatic.run_if_due()
        ready.clock.advance(days=1)
    history = names(ready)
    ready.clock.advance(days=3650)
    assert automatic.run_if_due()
    assert names(ready)[:-1] == history[-6:]


@pytest.mark.parametrize("shift", [timedelta(days=-2000), timedelta(days=-1), timedelta(hours=-2)])
def test_future_dated_backups_are_ignored_and_kept(
    ready: World, automatic: AutoBackup, shift: timedelta
) -> None:
    assert automatic.run_if_due()
    future = names(ready)[0]
    ready.clock.now += shift
    assert automatic.status().last_success_at is None
    assert automatic.run_if_due()
    assert automatic.status().last_success_at == ready.clock.now
    for _ in range(23):
        ready.clock.advance(hours=1)
        assert not automatic.run_if_due()
    assert future in names(ready)
    assert len(names(ready)) == 2


def test_future_dated_backups_do_not_count_as_kept(ready: World, automatic: AutoBackup) -> None:
    assert automatic.run_if_due()
    folder = folder_of(ready)
    blob = (folder / names(ready)[0]).read_bytes()
    future = [f"foyer-auto-203001{day:02}T120000Z.foyerbak" for day in range(1, 8)]
    for name in future:
        (folder / name).write_bytes(blob)
    for _ in range(40):
        ready.clock.advance(days=1)
        assert automatic.run_if_due()
    kept = names(ready)
    assert set(future) <= set(kept)
    assert len(kept) - len(future) == 31


def test_a_workdir_removed_meanwhile_is_tolerated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gone = tmp_path / f"{service.WORK_PREFIX}gone"
    monkeypatch.setattr(Path, "glob", lambda self, pattern: iter([gone]))
    service.remove_stale_workdirs(tmp_path)


def test_the_newest_backup_is_never_removed(ready: World, automatic: AutoBackup) -> None:
    assert automatic.run_if_due()
    ready.clock.advance(days=90)
    assert ready.settings.backup_passphrase_file is not None
    ready.settings.backup_passphrase_file.unlink()
    assert not automatic.run_if_due()
    assert len(names(ready)) == 1


@pytest.mark.parametrize(
    ("passphrase", "reason"),
    [
        (None, "no_passphrase"),
        ("", "no_passphrase"),
        ("too-short", "passphrase_too_short"),
        ("a" * 30, "passphrase_too_short"),
    ],
)
def test_disabled_without_a_usable_passphrase(
    tmp_path: Path, passphrase: str | None, reason: str
) -> None:
    world = configured(build_world(tmp_path), tmp_path, passphrase)
    with world.browser() as tab:
        assert tab.login().status_code == 200
        body = tab.get("/api/backup/status").json()
    assert body == {
        "enabled": False,
        "reason": reason,
        "last_success_at": None,
        "last_error": None,
        "retention_days": 30,
    }
    assert names(world) == []


def test_missing_folder_is_reported_not_created(ready: World, automatic: AutoBackup) -> None:
    folder_of(ready).rmdir()
    assert not automatic.run_if_due()
    assert automatic.status().reason == "folder_not_writable"
    assert not folder_of(ready).exists()


def test_demo_mode_never_writes(tmp_path: Path) -> None:
    base = configured(build_world(tmp_path, household=False), tmp_path)
    demo = World(replace(base.settings, demo=True), base.clock)
    with demo.browser() as tab:
        assert tab.login("Nico", "demo-foyer-lapin-bleu").status_code == 200
        assert tab.get("/api/backup/status").json()["reason"] == "demo"
    assert names(demo) == []


def test_no_backup_of_an_empty_household(tmp_path: Path) -> None:
    world = configured(build_world(tmp_path, household=False), tmp_path)
    with world.maker() as maker:
        assert not AutoBackup(AppContext(world.settings, maker, world.clock)).run_if_due()
    assert names(world) == []


def test_failure_is_reported_then_cleared(ready: World, automatic: AutoBackup) -> None:
    with data_lock(ready.settings.data_dir, exclusive=True):
        assert not automatic.run_if_due()
    assert "nouvel essai" in (automatic.status().last_error or "")
    assert names(ready) == []
    assert automatic.run_if_due()
    assert automatic.status().last_error is None


def test_the_app_backs_up_at_startup_and_restore_still_works(ready: World) -> None:
    with ready.browser() as tab:
        assert tab.login().status_code == 200
        deadline = time.monotonic() + 20
        while tab.get("/api/backup/status").json()["last_success_at"] is None:
            assert time.monotonic() < deadline
            time.sleep(0.05)
        blob = (folder_of(ready) / names(ready)[0]).read_bytes()
        body = {
            "password": ALEX_PASSWORD,
            "passphrase": PASSPHRASE,
            "content_base64": base64.b64encode(blob).decode(),
        }
        assert tab.post("/api/backup/restore", body).status_code == 204


def test_settings_from_environment() -> None:
    env = {"FOYER_BACKUP_DIR": "/backups", "FOYER_BACKUP_PASSPHRASE_FILE": "/run/x"}
    settings = Settings.from_env(env)
    assert settings.backup_dir == Path("/backups")
    assert settings.backup_passphrase_file == Path("/run/x")
    assert Settings.from_env({}).backup_dir is None
