"""Spec 6: every route except login, first launch and health requires a session."""

import re
from typing import Any

import pytest
from fastapi.routing import APIRoute, iter_route_contexts

from foyer.api.deps import require_session
from foyer.main import UNAUTHENTICATED_ALLOWLIST, create_app
from tests.conftest import Browser, World


def _depends_on_session(dependant: Any) -> bool:
    return dependant.call is require_session or any(
        _depends_on_session(child) for child in dependant.dependencies
    )


def _routes(world: World) -> dict[tuple[str, str], bool]:
    app = create_app(world.settings, world.clock)
    found = {}
    for context in iter_route_contexts(app.routes):
        # Mounts, websockets or plain Starlette routes would escape the dependency check.
        assert isinstance(context.original_route, APIRoute), context.path
        assert context.methods and context.path
        for method in context.methods:
            found[(method, context.path)] = _depends_on_session(context.dependant)
    return found


def _concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", path)


def test_routes_without_session_are_exactly_the_allowlist(world: World) -> None:
    open_routes = {route for route, protected in _routes(world).items() if not protected}
    assert open_routes == UNAUTHENTICATED_ALLOWLIST
    assert open_routes == {
        ("GET", "/health"),
        ("POST", "/api/auth/login"),
        ("GET", "/api/setup"),
        ("POST", "/api/setup"),
    }


@pytest.mark.parametrize("cookie", [None, "forged-token"])
def test_other_routes_answer_401(world: World, browser: Browser, cookie: str | None) -> None:
    if cookie:
        browser.client.cookies.set("foyer_session", cookie)
    protected = _routes(world).keys() - UNAUTHENTICATED_ALLOWLIST
    assert protected
    for method, path in protected:
        response = browser.request(method, _concrete(path))
        assert response.status_code == 401, (method, path)
