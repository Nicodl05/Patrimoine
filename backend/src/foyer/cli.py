"""Host commands (`foyer ...`)."""

import argparse
import getpass
import json
import sqlite3
import sys
from collections.abc import Sequence
from pathlib import Path

from foyer.config import Settings
from foyer.db import engine, migrate
from foyer.db.lock import LockError, data_lock
from foyer.services import members
from foyer.services.errors import InvalidInputError, NotFoundError


class PasswordMismatchError(Exception):
    """The two typed passwords differ."""


def _say(message: str) -> None:
    sys.stdout.write(message + "\n")


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    first = getpass.getpass("Nouveau mot de passe : ")
    if first != getpass.getpass("Confirmez le mot de passe : "):
        raise PasswordMismatchError("Les mots de passe ne correspondent pas")
    return first


def openapi_path() -> Path:
    """backend/openapi.json in a source checkout, else ./openapi.json."""
    backend = Path(__file__).resolve().parents[2]
    return (backend if (backend / "pyproject.toml").is_file() else Path.cwd()) / "openapi.json"


def _reset_password(args: argparse.Namespace, settings: Settings) -> None:
    password = _read_password(args.password_stdin)
    with data_lock(settings.data_dir):
        db_engine = engine.make_engine(settings.database_path)
        try:
            migrate.upgrade(db_engine)
            members.reset_password(engine.make_sessionmaker(db_engine), args.name, password)
        finally:
            db_engine.dispose()
    _say("Mot de passe modifié ; les sessions de ce membre sont fermées.")


def _openapi_dump(args: argparse.Namespace, settings: Settings) -> None:
    from foyer.main import create_app  # noqa: PLC0415  # keep other commands light

    output: Path = args.output or openapi_path()
    schema = create_app(settings).openapi()
    output.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _say(f"{output.name} écrit")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="foyer")
    commands = parser.add_subparsers(required=True)

    reset = commands.add_parser("reset-password", help="redéfinir un mot de passe oublié")
    reset.add_argument("name", help="prénom du membre")
    reset.add_argument("--password-stdin", action="store_true")
    reset.set_defaults(run=_reset_password)

    openapi = commands.add_parser("openapi").add_subparsers(required=True)
    dump = openapi.add_parser("dump", help="écrire le schéma OpenAPI")
    dump.add_argument("-o", "--output", type=Path)
    dump.set_defaults(run=_openapi_dump)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.run(args, Settings.from_env())
    except (InvalidInputError, LockError, NotFoundError, PasswordMismatchError) as exc:
        sys.stderr.write(f"erreur : {exc}\n")
        return 1
    except (OSError, sqlite3.Error) as exc:
        sys.stderr.write(f"erreur : {type(exc).__name__} lors de l'accès aux fichiers\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
