"""Encrypted backup: format, checks, restore safety. All data is fictitious."""

import json
import shutil
import sqlite3
import struct
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest

from foyer.backup import container, database, passphrase, service
from foyer.backup.errors import BackupError
from foyer.db import migrate
from foyer.db.lock import LockError
from tests.conftest import World

PASSPHRASE = "fictitious-orbit-walnut-cellar-42"


def run_sql(path: Path, *statements: str) -> list[object]:
    with closing(sqlite3.connect(path)) as connection, connection:
        return [row for sql in statements for row in connection.execute(sql).fetchall()]


def members_of(world: World) -> list[object]:
    return run_sql(world.settings.database_path, "SELECT name FROM members ORDER BY name")


def export(world: World, tmp_path: Path) -> Path:
    target = tmp_path / "copy.foyerbak"
    service.export_backup(world.settings, target, PASSPHRASE, world.clock)
    return target


def kept_copies(world: World) -> list[Path]:
    return sorted(world.settings.data_dir.glob(f"foyer.db{service.PRE_RESTORE_SUFFIX}*"))


def assert_no_leftovers(world: World) -> None:
    assert not list(world.settings.data_dir.glob(f"{service.WORK_PREFIX}*"))


def assert_rejected(world: World, backup: Path, match: str, secret: str = PASSPHRASE) -> None:
    """Both commands refuse, and the live database is left as it was."""
    before = world.settings.database_path.read_bytes()
    for action in (service.verify_backup, service.restore_backup):
        with pytest.raises(BackupError, match=match):
            action(world.settings, backup, secret)
    assert world.settings.database_path.read_bytes() == before
    assert not kept_copies(world)
    assert_no_leftovers(world)


def test_round_trip(world: World, tmp_path: Path) -> None:
    backup = export(world, tmp_path)
    assert backup.stat().st_mode & 0o777 == 0o600
    header = backup.read_bytes()[: container.HEADER_BYTES]
    assert header[:13] == b"FOYERBK\x00\x01\x01\x11\x08\x01"
    run_sql(world.settings.database_path, "DELETE FROM members WHERE name = 'Sam'")

    manifest = service.verify_backup(world.settings, backup, PASSPHRASE)
    assert manifest.counts["members"] == 2
    assert members_of(world) == [("Alex",)]
    service.restore_backup(world.settings, backup, PASSPHRASE)

    assert members_of(world) == [("Alex",), ("Sam",)]
    live = world.settings.database_path
    [kept] = kept_copies(world)
    assert run_sql(kept, "SELECT count(*) FROM members") == [(1,)]
    assert kept.stat().st_mode & 0o077 == 0
    assert live.stat().st_mode & 0o077 == 0
    assert_no_leftovers(world)


def test_restore_into_an_empty_data_dir(world: World, tmp_path: Path) -> None:
    backup = export(world, tmp_path)
    shutil.rmtree(world.settings.data_dir)
    service.restore_backup(world.settings, backup, PASSPHRASE)
    assert members_of(world) == [("Alex",), ("Sam",)]


def test_damaged_live_database_is_kept_raw(world: World, tmp_path: Path) -> None:
    backup = export(world, tmp_path)
    live = world.settings.database_path
    live.write_bytes(b"damaged" * 1000)
    service.restore_backup(world.settings, backup, PASSPHRASE)
    [kept] = kept_copies(world)
    assert kept.read_bytes() == b"damaged" * 1000
    assert members_of(world) == [("Alex",), ("Sam",)]


def test_wrong_passphrase(world: World, tmp_path: Path) -> None:
    assert_rejected(world, export(world, tmp_path), "wrong passphrase", PASSPHRASE + "x")


# version, kdf, log2N, r, p, salt, nonce, ciphertext, tag
@pytest.mark.parametrize("offset", [0, 8, 9, 10, 11, 12, 13, 29, 41, 200, -1])
def test_any_flipped_bit_is_rejected(world: World, tmp_path: Path, offset: int) -> None:
    backup = export(world, tmp_path)
    data = bytearray(backup.read_bytes())
    data[offset] ^= 1
    backup.write_bytes(bytes(data))
    assert_rejected(world, backup, "backup|derivation")


@pytest.mark.parametrize("size", [0, 7, 30, 41, 56, 500, -1])
def test_truncation_is_rejected(world: World, tmp_path: Path, size: int) -> None:
    backup = export(world, tmp_path)
    backup.write_bytes(backup.read_bytes()[:size])
    assert_rejected(world, backup, "truncated|damaged")


@pytest.mark.parametrize("log2_n", [1, 14, 16, 18, 20, 255])
def test_key_derivation_cost_is_bounded(world: World, tmp_path: Path, log2_n: int) -> None:
    backup = export(world, tmp_path)
    data = bytearray(backup.read_bytes())
    data[10] = log2_n
    backup.write_bytes(bytes(data))
    assert_rejected(world, backup, "derivation")


@pytest.mark.parametrize(
    ("statement", "match"),
    [
        (
            "CREATE TRIGGER evil AFTER INSERT ON sessions BEGIN DELETE FROM members; END",
            "schema",
        ),
        ("CREATE VIEW evil AS SELECT password_hash FROM members", "schema"),
        ("ALTER TABLE members ADD COLUMN extra TEXT", "schema"),
        ("DROP INDEX ix_sessions_member_id", "schema"),
        (
            "INSERT INTO sessions (token_hash, member_id, device_label, created_at, "
            "last_seen_at, expires_at) VALUES ('x', 999, 'x', '2026-01-01', '2026-01-01', "
            "'2026-01-01')",
            "references",
        ),
        ("UPDATE alembic_version SET version_num = '9999'", "newer"),
        (
            "INSERT INTO loans (name, owner_id, remaining_cents, note, ownership_first_bp) "
            "VALUES ('x', 1, 1, '', 5000)",
            "ownership_first_bp",
        ),
        (
            "INSERT INTO loans (name, owner_id, remaining_cents, note, ownership_first_bp) "
            "VALUES ('x', NULL, 1, '', 10001)",
            "ownership_first_bp",
        ),
        (
            "INSERT INTO loans (name, remaining_cents, note, balance_mode) "
            "VALUES ('x', 1, '', 'auto')",
            "balance_mode",
        ),
        (
            "INSERT INTO loans (name, remaining_cents, note, duration_months) "
            "VALUES ('x', 1, '', 0)",
            "balance_mode",
        ),
        (
            "INSERT INTO loans (name, remaining_cents, note, start_date) "
            "VALUES ('x', 1, '', '9999-01-01')",
            "start_date",
        ),
        (
            "INSERT INTO loans (name, remaining_cents, note, rate_bp) VALUES ('x', 1, '', 3.5)",
            "rate_bp",
        ),
    ],
)
def test_untrusted_content_is_rejected(
    world: World, tmp_path: Path, statement: str, match: str
) -> None:
    run_sql(world.settings.database_path, statement)
    assert_rejected(world, export(world, tmp_path), match)


def test_database_without_revision_is_not_exported(world: World, tmp_path: Path) -> None:
    run_sql(world.settings.database_path, "DELETE FROM alembic_version")
    with pytest.raises(BackupError, match="revision"):
        export(world, tmp_path)
    assert_no_leftovers(world)


def forge(backup: Path, **changes: object) -> None:
    """Re-encrypt a backup with an altered manifest."""
    plaintext = container.decrypt(backup.read_bytes(), PASSPHRASE)
    (size,) = struct.unpack_from(">I", plaintext)
    manifest = json.loads(plaintext[4 : 4 + size]) | changes
    header = json.dumps(manifest).encode()
    body = struct.pack(">I", len(header)) + header + plaintext[4 + size :]
    backup.write_bytes(container.encrypt(body, PASSPHRASE))


@pytest.mark.parametrize(
    ("changes", "match"),
    [({"counts": {"members": 3}}, "manifest"), ({"unknown": 1}, "unreadable")],
)
def test_manifest_must_match(
    world: World, tmp_path: Path, changes: dict[str, object], match: str
) -> None:
    backup = export(world, tmp_path)
    forge(backup, **changes)
    assert_rejected(world, backup, match)


def test_content_that_is_not_a_database(world: World, tmp_path: Path) -> None:
    backup = tmp_path / "junk.foyerbak"
    header = json.dumps({"revision": "0001", "counts": {}, "app_version": "0", "created_at": ""})
    body = struct.pack(">I", len(header)) + header.encode() + b"not a database" * 100
    backup.write_bytes(container.encrypt(body, PASSPHRASE))
    assert_rejected(world, backup, "usable database")


def newer_migrations(tmp_path: Path) -> Path:
    """A copy of the migrations with one more revision."""
    target = tmp_path / "migrations"
    shutil.copytree(migrate.migrations_dir(), target)
    (target / "versions" / "9001_test.py").write_text(
        "from alembic import op\n"
        "revision = '9001'\n"
        "down_revision = '0010'\n"
        "def upgrade() -> None:\n"
        "    op.execute('CREATE TABLE extra (id INTEGER PRIMARY KEY)')\n"
    )
    return target


def test_older_backup_is_migrated(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backup = export(world, tmp_path)
    newer = newer_migrations(tmp_path)
    monkeypatch.setattr(migrate, "migrations_dir", lambda: newer)
    service.restore_backup(world.settings, backup, PASSPHRASE)
    with database.connect(world.settings.database_path) as connection:
        assert database.revision(connection) == "9001"


def test_newer_backup_is_refused(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    newer = newer_migrations(tmp_path)
    with monkeypatch.context() as patch:
        patch.setattr(migrate, "migrations_dir", lambda: newer)
        database.upgrade(world.settings.database_path)
        backup = export(world, tmp_path)
    assert_rejected(world, backup, "newer")


def test_restore_leaves_no_valid_session(world: World, tmp_path: Path) -> None:
    with world.browser() as tab:
        assert tab.login().status_code == 200
        tab.login("Sam", "wrong-password-entirely")
        backup = export(world, tmp_path)  # while the app runs
        cookies = dict(tab.client.cookies)
    service.restore_backup(world.settings, backup, PASSPHRASE)
    for table in database.PURGED_TABLES:
        assert run_sql(world.settings.database_path, f"SELECT count(*) FROM {table}") == [(0,)]  # noqa: S608
    with world.browser() as tab:
        tab.client.cookies.update(cookies)
        assert tab.get("/api/auth/me").status_code == 401


def test_restore_is_refused_while_the_app_runs(world: World, tmp_path: Path) -> None:
    backup = export(world, tmp_path)
    with world.browser():
        service.verify_backup(world.settings, backup, PASSPHRASE)
        with pytest.raises(LockError, match="arrêtez-la"):
            service.restore_backup(world.settings, backup, PASSPHRASE)
    service.restore_backup(world.settings, backup, PASSPHRASE)


def test_export_never_overwrites_another_file(world: World, tmp_path: Path) -> None:
    with pytest.raises(BackupError, match="not overwriting"):
        service.export_backup(world.settings, world.settings.database_path, PASSPHRASE)
    backup = export(world, tmp_path)
    assert export(world, tmp_path) == backup


@pytest.mark.parametrize("value", ["short-passphrase", "a" * 30, ""])
def test_weak_passphrases_are_refused(tmp_path: Path, value: str) -> None:
    file = tmp_path / "pass"
    file.write_text(value + "\n")
    with pytest.raises(BackupError):
        passphrase.read_passphrase({passphrase.FILE_VARIABLE: str(file)}, new=True)


def test_common_passphrase_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(passphrase, "common_passwords", lambda: frozenset({PASSPHRASE}))
    with pytest.raises(BackupError, match="common"):
        passphrase.check_policy(PASSPHRASE)


def test_passphrase_prompt_asks_twice_for_a_new_one(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = iter([PASSPHRASE, PASSPHRASE + "typo", PASSPHRASE])
    monkeypatch.setattr("getpass.getpass", lambda _prompt: next(answers))
    with pytest.raises(BackupError, match="do not match"):
        passphrase.read_passphrase({}, new=True)
    assert passphrase.read_passphrase({}, new=False) == PASSPHRASE


@pytest.mark.parametrize("from_demo", [True, False])
def test_restore_refuses_a_mode_mismatch(world: World, tmp_path: Path, from_demo: bool) -> None:
    demo_settings = replace(world.settings, demo=True)
    shutil.copy(world.settings.database_path, demo_settings.database_path)
    source = demo_settings if from_demo else world.settings
    destination = world.settings if from_demo else demo_settings
    target = tmp_path / "mode.foyerbak"
    assert service.export_backup(source, target, PASSPHRASE).demo is from_demo
    before = destination.database_path.read_bytes()
    for action in (service.verify_backup, service.restore_backup):
        with pytest.raises(BackupError, match="FOYER_DEMO"):
            action(destination, target, PASSPHRASE)
    assert destination.database_path.read_bytes() == before
    service.restore_backup(source, target, PASSPHRASE)
