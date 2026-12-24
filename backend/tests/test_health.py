import pytest

from tests.conftest import Browser


def test_health_is_not_under_api(browser: Browser) -> None:
    response = browser.get("/health")
    assert response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"
    assert browser.get("/api/health").status_code == 404


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [("GET", "/health/", 404), ("GET", "/health/x", 404), ("POST", "/health", 405)],
)
def test_health_is_never_answered_by_the_spa(
    browser: Browser, method: str, path: str, status: int
) -> None:
    response = browser.request(method, path)
    assert response.status_code == status
    assert "<title>" not in response.text
