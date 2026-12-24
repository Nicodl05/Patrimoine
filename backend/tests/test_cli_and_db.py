import io
import json
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text

from foyer import cli
from foyer.db import engine, migrate
from foyer.db.models import Base
from tests.conftest import ALEX_PASSWORD, World

NEW_PASSWORD = "a-long-fictitious-passphrase"


@pytest.fixture
def env(world: World, monkeypatch: pytest.MonkeyPatch) -> World:
    monkeypatch.setenv("FOYER_DATA_DIR", str(world.settings.data_dir))
    return world


def _stdin(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(value + "\n"))


def test_reset_password(env: World, monkeypatch: pytest.MonkeyPatch) -> None:
    with env.browser() as tab:
        assert tab.login().status_code == 200
        for _ in range(6):
            tab.login(password="wrong-password-value")
        assert tab.login().status_code == 429
        _stdin(monkeypatch, NEW_PASSWORD)
        assert cli.main(["reset-password", "alex", "--password-stdin"]) == 0
        assert tab.get("/api/auth/me").status_code == 401
        assert tab.login().status_code == 401
        assert tab.login(password=NEW_PASSWORD).status_code == 200


@pytest.mark.parametrize(
    "case",
    [("Nobody", NEW_PASSWORD, "Aucun membre"), ("Alex", "too-short", "entre 12 et")],
)
def test_reset_password_errors(
    env: World,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: tuple[str, str, str],
) -> None:
    name, password, message = case
    _stdin(monkeypatch, password)
    assert cli.main(["reset-password", name, "--password-stdin"]) == 1
    assert message in capsys.readouterr().err
    with env.browser() as tab:
        assert tab.login("Alex", ALEX_PASSWORD).status_code == 200


def test_reset_password_prompts_twice(env: World, monkeypatch: pytest.MonkeyPatch) -> None:
    answers = iter([NEW_PASSWORD, NEW_PASSWORD + "typo", NEW_PASSWORD, NEW_PASSWORD])
    monkeypatch.setattr("getpass.getpass", lambda _prompt: next(answers))
    assert cli.main(["reset-password", "Alex"]) == 1
    assert cli.main(["reset-password", "Alex"]) == 0


@pytest.mark.parametrize("command", ["keys", "member", "backup", "serve", "db"])
def test_removed_commands(command: str) -> None:
    with pytest.raises(SystemExit):
        cli.main([command])


def test_openapi_file_is_current(env: World, tmp_path: Path) -> None:
    output = tmp_path / "openapi.json"
    assert cli.main(["openapi", "dump", "-o", str(output)]) == 0
    committed = json.loads(cli.openapi_path().read_text())
    assert json.loads(output.read_text()) == committed
    assert {"/api/auth/login", "/api/setup", "/api/members"} <= set(committed["paths"])


def test_migration_matches_models_and_uses_wal(tmp_path: Path) -> None:
    db_engine = engine.make_engine(tmp_path / "data" / "foyer.db")
    migrate.upgrade(db_engine)
    migrate.upgrade(db_engine)
    with db_engine.connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
    assert (tmp_path / "data" / "foyer.db").stat().st_mode & 0o077 == 0
    db_engine.dispose()
