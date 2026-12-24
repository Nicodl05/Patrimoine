"""Passbooks and deposits."""

from collections.abc import Iterator

import pytest

from foyer.domain.investments import PASSBOOK_TYPES
from tests.conftest import Browser
from tests.investments.test_api import SAM, URL, add, history, read


@pytest.fixture
def tab(browser: Browser) -> Iterator[Browser]:
    assert browser.login().status_code == 200
    yield browser


@pytest.mark.parametrize("kind", PASSBOOK_TYPES)
def test_passbook_is_french_cash_without_lines(tab: Browser, kind: str) -> None:
    item = add(tab, 1_000, type=kind, owner_id=SAM)
    data = read(tab)
    assert data["investments"][0]["wealth_class"] == "cash"
    assert data["investments"][0]["asset_classes"] == {"cash": 10_000}
    assert data["investments"][0]["zones"] == {"france": 10_000}
    assert data["wealth"]["classes"][0]["wealth_class"] == "cash"
    line = {"kind": "cash", "name": "x", "cash_cents": 1}
    assert tab.post(f"{URL}/{item}/lines", line).status_code == 409


def test_livret_jeune_is_personal(tab: Browser) -> None:
    body = {"name": "L", "type": "livret_jeune", "value_cents": 0}
    assert tab.post(URL, body).status_code == 422
    item = add(tab, 0, type="livret_jeune", owner_id=SAM)
    assert tab.patch(f"{URL}/{item}", {"owner_id": None}).status_code == 422
    common = add(tab, 0, type="livret_a")
    assert tab.patch(f"{URL}/{common}", {"type": "livret_jeune"}).status_code == 422


def test_deposit_and_withdrawal(tab: Browser) -> None:
    item = add(tab, 1_000, type="livret_a")
    url = f"{URL}/{item}/deposits"
    assert tab.post(url, {"amount_cents": 500}).status_code == 200
    assert tab.post(url, {"amount_cents": -1_500}).status_code == 200
    assert history(read(tab)) == [("2026-03-01", 0)]
    assert tab.post(url, {"amount_cents": -1}).status_code == 422
    assert tab.post(url, {"amount_cents": 1.5}).status_code == 422
    assert tab.post(url, {"amount_cents": 10**15}).status_code == 422
    assert read(tab)["investments"][0]["value_cents"] == 0
    assert tab.post(f"{URL}/999/deposits", {"amount_cents": 1}).status_code == 404


def test_deposit_refused_with_lines(tab: Browser) -> None:
    item = add(tab, 0, type="pea")
    line = {"kind": "cash", "name": "x", "cash_cents": 100}
    assert tab.post(f"{URL}/{item}/lines", line).status_code == 201
    assert tab.post(f"{URL}/{item}/deposits", {"amount_cents": 1}).status_code == 422
