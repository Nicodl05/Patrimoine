"""Host allowlist, headers, CSRF, Origin, content type, SPA and unknown routes."""

import logging
from pathlib import Path

import pytest

from foyer.api import health
from foyer.api.middleware import origin_allowed
from foyer.config import Settings
from tests.conftest import ALEX_PASSWORD, Browser, World

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; "
    "form-action 'self'; frame-ancestors 'none'"
)


def test_health_body_and_headers(browser: Browser) -> None:
    response = browser.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    headers = response.headers
    assert headers["content-security-policy"] == CSP
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["permissions-policy"] == "camera=(), microphone=(), geolocation=()"
    assert headers["cross-origin-opener-policy"] == "same-origin"
    assert headers["cross-origin-resource-policy"] == "same-origin"
    assert headers["cache-control"] == "no-store"
    assert "strict-transport-security" not in headers
    assert "access-control-allow-origin" not in headers


@pytest.mark.parametrize(
    "host",
    [
        "evil.example",
        "localhost.evil.example",
        "foyer.example.ts.net",
        "localhost:abc",
        "[::1]:8000",
        "",
    ],
)
def test_foreign_host_is_rejected_before_routing(browser: Browser, host: str) -> None:
    for path in ("/health", "/", "/api/nope"):
        response = browser.get(path, headers={"Host": host})
        assert response.status_code == 400
        assert response.headers["content-type"] == "application/problem+json"
        assert response.headers["content-security-policy"] == CSP


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "127.0.0.1:8000", "localhost:5173"])
def test_loopback_hosts_are_accepted(browser: Browser, host: str) -> None:
    assert browser.get("/health", headers={"Host": host}).status_code == 200


def test_default_configuration() -> None:
    settings = Settings.from_env({})
    assert settings.data_dir == Path("~/.local/share/foyer").expanduser()
    assert settings.static_dir is None


@pytest.mark.parametrize(
    ("origin", "host", "allowed"),
    [
        ("http://localhost:8000", "localhost:8000", True),
        ("http://127.0.0.1:8000/page?x=1", "127.0.0.1:8000", True),
        ("https://foyer.example.ts.net", "foyer.example.ts.net", False),
        ("http://localhost:9999", "localhost:8000", False),
        ("http://127.0.0.1:8000", "localhost:8000", False),
        ("https://localhost:8000", "localhost:8000", False),
        ("http://localhost.evil.example:8000", "localhost:8000", False),
        ("http://user@localhost:8000", "localhost:8000", False),
        ("http://localhost:99999", "localhost:8000", False),
        ("null", "localhost:8000", False),
    ],
)
def test_origin_rule(origin: str, host: str, allowed: bool) -> None:
    assert origin_allowed(origin, host) is allowed


LOGIN = {"name": "Alex", "password": ALEX_PASSWORD}


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Origin": "http://evil.example"},
        {"Origin": "null"},
        {"Origin": "http://localhost:8000", "Sec-Fetch-Site": "cross-site"},
        {"Referer": "http://evil.example/localhost"},
    ],
)
def test_unsafe_request_needs_allowed_origin(browser: Browser, headers: dict[str, str]) -> None:
    response = browser.client.post("/api/auth/login", json=LOGIN, headers=headers)
    assert response.status_code == 403


def test_referer_is_accepted_without_origin(browser: Browser) -> None:
    response = browser.client.post(
        "/api/auth/login", json=LOGIN, headers={"Referer": "http://localhost:8000/login"}
    )
    assert response.status_code == 200


@pytest.mark.parametrize("content_type", ["text/plain", "application/x-www-form-urlencoded", None])
def test_body_must_be_json(browser: Browser, content_type: str | None) -> None:
    headers = {"Content-Type": content_type} if content_type else {}
    response = browser.request("POST", "/api/auth/login", content=b"{}", headers=headers)
    assert response.status_code == 415


def test_csrf_token_is_required_and_bound_to_the_session(browser: Browser) -> None:
    browser.login()
    stale = browser.csrf
    browser.login()
    good = browser.csrf
    assert good != stale
    for bad in ("", "0" * 64, good[:-1], stale):
        browser.csrf = bad
        assert browser.post("/api/auth/logout").status_code == 403
        assert browser.delete("/api/auth/sessions/1").status_code == 403
        assert browser.patch("/api/members/1", {"color": "#000000"}).status_code == 403
        assert browser.put("/api/members/me/password", {}).status_code == 403
    browser.csrf = good
    assert browser.get("/api/auth/me").json()["csrf_token"] == good
    assert browser.post("/api/auth/logout").status_code == 204


@pytest.mark.parametrize("path", ["/api/nope", "/api", "/api/", "/docs", "/openapi.json"])
def test_unknown_routes(browser: Browser, path: str) -> None:
    response = browser.get(path)
    if path.startswith("/api"):
        assert response.status_code == 404
        assert response.headers["content-type"] == "application/problem+json"
    else:  # no docs: the SPA answers
        assert "<title>Foyer</title>" in response.text
    assert browser.post("/api/nope").status_code == 404


def test_wrong_method_is_a_problem(browser: Browser) -> None:
    response = browser.get("/api/auth/login")
    assert response.status_code == 405
    assert response.headers["content-type"] == "application/problem+json"


def test_spa_serves_files_without_escaping_the_directory(browser: Browser) -> None:
    assert browser.get("/assets/app.js").text == "// app"
    assert browser.get("/favicon.svg").text == "<svg/>"
    for path in ("/", "/budget/2026", "/%2e%2e/outside.txt", "/..%2foutside.txt"):
        assert "<title>Foyer</title>" in browser.get(path).text
    assert browser.get("/assets/missing.js").status_code == 404
    assert browser.post("/").status_code == 405


@pytest.mark.parametrize("chunked", [False, True])
def test_oversized_body_is_refused(browser: Browser, chunked: bool) -> None:
    payload = b'{"name": "' + b"a" * 20_000 + b'"}'
    content = iter([payload]) if chunked else payload
    response = browser.request(
        "POST",
        "/api/auth/login",
        content=content,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.headers["content-type"] == "application/problem+json"


def test_validation_errors_do_not_echo_input(browser: Browser) -> None:
    response = browser.post("/api/auth/login", {"name": "Alex", "password": "s3cr3t", "x": "zz"})
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert "s3cr3t" not in response.text
    assert "zz" not in response.text


def test_logs_contain_no_secret_name_or_query(
    browser: Browser, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    logging.getLogger("foyer").addHandler(caplog.handler)
    try:
        browser.login()
        browser.login(password="wrong-password-value")
        browser.get("/health?token=query-secret")
        browser.get("/path-with-secret-name")
    finally:
        logging.getLogger("foyer").removeHandler(caplog.handler)
    server_logs = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("foyer"))
    assert "POST /api/auth/login 200" in server_logs
    forbidden = [
        ALEX_PASSWORD,
        "wrong-password-value",
        "query-secret",
        "secret-name",
        "Alex",
        browser.csrf,
        *browser.client.cookies.values(),
    ]
    for value in forbidden:
        assert value not in server_logs
    assert logging.getLogger("uvicorn.access").disabled


def test_unhandled_error_is_generic_and_not_logged_verbatim(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    detail = "-".join(("sensitive", "detail"))

    def boom() -> None:
        raise RuntimeError(detail)

    monkeypatch.setattr(health.schemas, "Health", boom)
    with world.browser() as tab:
        logging.getLogger("foyer").addHandler(caplog.handler)
        try:
            response = tab.get("/health")
        finally:
            logging.getLogger("foyer").removeHandler(caplog.handler)
    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    assert response.headers["content-security-policy"] == CSP
    assert "sensitive-detail" not in response.text
    assert "unhandled RuntimeError" in caplog.text
    assert "sensitive-detail" not in caplog.text
