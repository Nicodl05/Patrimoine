"""Shared fixtures. All people and secrets are fictitious."""

import socket
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from foyer.config import Settings
from foyer.db import engine, migrate
from foyer.main import create_app
from foyer.services import members

ALEX_PASSWORD = "correct-horse-battery-kite-77"
SAM_PASSWORD = "lantern-orchid-quarry-vessel-91"
ORIGIN = "http://localhost:8000"

_LOOPBACK = {"localhost", "127.0.0.1", "::1"}


class BlockedNetworkError(Exception):
    pass


def _check_address(address: object) -> None:
    if isinstance(address, tuple) and address[0] not in _LOOPBACK:
        raise BlockedNetworkError("outbound network is forbidden in tests")


@pytest.fixture(autouse=True)
def _socket_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex
    real_sendto = socket.socket.sendto
    real_getaddrinfo = socket.getaddrinfo

    def connect(self: socket.socket, address: Any) -> None:
        _check_address(address)
        real_connect(self, address)

    def connect_ex(self: socket.socket, address: Any) -> int:
        _check_address(address)
        return real_connect_ex(self, address)

    def sendto(self: socket.socket, data: Any, *args: Any) -> int:
        _check_address(args[-1])
        return real_sendto(self, data, *args)

    def getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        if host is not None and host not in _LOOPBACK:
            raise BlockedNetworkError("name resolution is forbidden in tests")
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket.socket, "sendto", sendto)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


def make_settings(root: Path) -> Settings:
    static = root / "static"
    (static / "assets").mkdir(parents=True, exist_ok=True)
    (static / "index.html").write_text("<!doctype html><title>Foyer</title>")
    (static / "assets" / "app.js").write_text("// app")
    (static / "favicon.svg").write_text("<svg/>")
    (root / "outside.txt").write_text("outside")
    return Settings(data_dir=root / "data", static_dir=static)


class Browser:
    """A TestClient behaving like a same-origin browser tab."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.csrf = ""

    def request(self, method: str, path: str, *, headers: Any = None, **kwargs: Any) -> Any:
        merged = {"Origin": ORIGIN, "X-CSRF-Token": self.csrf, **(headers or {})}
        response = self.client.request(method, path, headers=merged, **kwargs)
        if response.content and response.headers.get("content-type") == "application/json":
            body = response.json()
            if isinstance(body, dict) and "csrf_token" in body:
                self.csrf = body["csrf_token"]
        return response

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, json: Any = None, **kwargs: Any) -> Any:
        return self.request("POST", path, json=json, **kwargs)

    def patch(self, path: str, json: Any = None, **kwargs: Any) -> Any:
        return self.request("PATCH", path, json=json, **kwargs)

    def put(self, path: str, json: Any = None, **kwargs: Any) -> Any:
        return self.request("PUT", path, json=json, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> Any:
        return self.request("DELETE", path, **kwargs)

    def login(self, name: str = "Alex", password: str = ALEX_PASSWORD, **extra: Any) -> Any:
        return self.post("/api/auth/login", {"name": name, "password": password, **extra})


@dataclass
class World:
    settings: Settings
    clock: FakeClock

    @contextmanager
    def browser(self) -> Iterator[Browser]:
        """A new app process plus client on the same database."""
        app = create_app(self.settings, self.clock)
        with TestClient(app, base_url=ORIGIN) as client:
            yield Browser(client)

    @contextmanager
    def maker(self) -> Iterator[engine.SessionMaker]:
        db_engine = engine.make_engine(self.settings.database_path)
        try:
            yield engine.make_sessionmaker(db_engine)
        finally:
            db_engine.dispose()


def build_world(root: Path, *, household: bool = True) -> World:
    world = World(make_settings(root), FakeClock())
    db_engine = engine.make_engine(world.settings.database_path)
    migrate.upgrade(db_engine)
    if household:
        members.create_household(
            engine.make_sessionmaker(db_engine),
            [
                members.NewMember("Alex", "#2563eb", ALEX_PASSWORD),
                members.NewMember("Sam", "#dc2626", SAM_PASSWORD),
            ],
            world.clock,
        )
    db_engine.dispose()
    return world


@pytest.fixture
def world(tmp_path: Path) -> World:
    return build_world(tmp_path)


@pytest.fixture
def empty_world(tmp_path: Path) -> World:
    """A first launch: no member yet."""
    return build_world(tmp_path, household=False)


@pytest.fixture
def browser(world: World) -> Iterator[Browser]:
    with world.browser() as tab:
        yield tab
