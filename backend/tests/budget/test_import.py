from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from foyer.api.middleware import IMPORT_MAX_BODY_BYTES
from foyer.importers import budget_csv
from foyer.services import budget
from tests.conftest import ALEX_PASSWORD, SAM_PASSWORD, Browser, World

FIXTURES = Path(__file__).parent.parent / "fixtures"
VALID = (FIXTURES / "budget_valid.csv").read_text(encoding="utf-8")
ERRORS = (FIXTURES / "budget_errors.csv").read_text(encoding="utf-8")
HEADER = "libelle;categorie;type;montant\n"
PREVIEW = "/api/budget/import/preview"
CONFIRM = "/api/budget/import/confirm"


@pytest.fixture
def tab(browser: Browser) -> Iterator[Browser]:
    assert browser.login().status_code == 200
    yield browser


def _budget(tab: Browser) -> dict[str, Any]:
    return tab.get("/api/budget").json()


def _box(data: dict[str, Any], name: str) -> dict[str, Any]:
    return next(box for box in data["boxes"] if box["name"] == name)


def _placeholder(tab: Browser, box_name: str, label: str, owner: int | None = None) -> int:
    box_id = _box(_budget(tab), box_name)["id"]
    body = {"box_id": box_id, "name": label, "amount_cents": 0, "owner_id": owner}
    return tab.post("/api/lines", body).json()["id"]


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("0", 0),
        ("1234,56", 123_456),
        ("1 234,5", 123_450),
        ("1\u202f234.56 €", 123_456),
        ("1.234,56", None),
        ("-1", None),
        ("1,234", None),
        ("12 34", None),
        ("", None),
        ("9" * 40, None),
    ],
)
def test_parse_amount(text: str, cents: int | None) -> None:
    assert budget_csv.parse_amount(text) == cents


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("", "vide"),
        (HEADER, "aucune ligne"),
        ("libelle;type;montant\n", "categorie"),
        ("libelle;categorie;type;montant;part_Zoe\n", "aucun membre"),
        ("libelle;categorie;type;montant;autre\n", "inconnue"),
        ("libelle;categorie;type;montant;Montant\n", "double"),
        (HEADER + 'a;b;"c"d;1\n', "illisible"),
        (HEADER + "\ufffd;b;EXPENSE;1\n", "UTF-8"),
        ("x" * 100_001, "volumineux"),
        (HEADER + "a;b;EXPENSE;1\n" * 501, "500"),
    ],
)
def test_file_errors(tab: Browser, content: str, message: str) -> None:
    data = tab.post(PREVIEW, {"content": content}).json()
    assert not data["valid"]
    assert message in data["errors"][0]
    assert tab.post(CONFIRM, {"content": content}).status_code == 422


def test_row_errors_block_the_whole_import(tab: Browser) -> None:
    before = _budget(tab)
    data = tab.post(PREVIEW, {"content": ERRORS}).json()
    assert not data["valid"]
    assert [bool(row["errors"]) for row in data["rows"]] == [False] + [True] * 5
    assert [row["line_number"] for row in data["rows"]] == [2, 3, 4, 5, 6, 7]
    assert len(data["rows"][3]["errors"]) == 2
    response = tab.post(CONFIRM, {"content": ERRORS})
    assert response.status_code == 422
    assert response.json()["title"].startswith("Ligne 3 : ")
    assert _budget(tab) == before


def test_fixed_shares_must_add_up(tab: Browser) -> None:
    content = (
        "libelle;categorie;type;montant;repartition;part_alex;part_sam\n"
        "a;Transport;EXPENSE;10;FIXED;4;5\n"
    )
    row = tab.post(PREVIEW, {"content": content}).json()["rows"][0]
    assert row["errors"][0].startswith("La somme des montants fixes")


def test_preview_then_confirm(tab: Browser) -> None:
    salary = _placeholder(tab, "Revenus", "Salaire Alex", owner=1)
    mortgage = _placeholder(tab, "Logement", "Prêt immobilier")
    before = _budget(tab)

    preview = tab.post(PREVIEW, {"content": VALID}).json()
    assert preview["valid"], preview
    assert preview["missing_boxes"] == ["Animaux"]
    assert preview["replaced_count"] == 2
    assert [row["replaces_line_id"] for row in preview["rows"][:3]] == [salary, None, mortgage]
    assert _budget(tab) == before

    refused = tab.post(CONFIRM, {"content": VALID})
    assert refused.status_code == 422
    assert refused.json()["fields"] == ["body.create_missing_boxes"]
    assert _budget(tab) == before

    response = tab.post(CONFIRM, {"content": VALID, "create_missing_boxes": True})
    assert response.status_code == 200, response.text
    result = response.json()
    assert (result["imported_count"], result["replaced_count"]) == (6, 2)
    assert result["created_boxes"] == ["Animaux"]
    data = result["budget"]
    assert data == _budget(tab)
    assert [line["id"] for line in _box(data, "Logement")["lines"]] == [mortgage]
    assert _box(data, "Revenus")["monthly_cents"] == 500_000
    assert [s["amount_cents"] for s in _box(data, "Alimentation")["lines"][0]["shares"]] == [
        6001,
        4000,
    ]
    assert _box(data, "Alimentation")["lines"][0]["note"] == "ticket ; marche"
    pets = _box(data, "Animaux")
    assert [line["monthly_cents"] for line in pets["lines"]] == [1000, 0]
    assert [s["amount_cents"] for s in pets["lines"][0]["shares"]] == [400, 600]
    assert data["boxes"][-1]["name"] == "Épargne"


def test_confirm_is_transactional(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    real = budget.add_line
    calls = []

    def failing(*args: Any) -> Any:
        calls.append(args)
        if len(calls) == 3:
            raise budget.NotFoundError
        return real(*args)

    with world.browser() as tab:
        tab.login()
        before = _budget(tab)
        monkeypatch.setattr(budget, "add_line", failing)
        response = tab.post(CONFIRM, {"content": VALID, "create_missing_boxes": True})
        assert response.status_code == 404
        assert _budget(tab) == before


@pytest.mark.parametrize("path", [PREVIEW, CONFIRM])
def test_import_guards(tab: Browser, path: str) -> None:
    large = HEADER + "a;Transport;EXPENSE;1\n" + ";;;\n" * 5000  # above the 16 KiB default
    assert tab.post(path, {"content": large}).status_code == 200
    assert tab.post(path, {"content": "x" * IMPORT_MAX_BODY_BYTES}).status_code == 413
    tab.csrf = "wrong"
    assert tab.post(path, {"content": VALID}).status_code == 403


@pytest.mark.parametrize("kind", ["INCOME", "TAX"])
def test_income_and_tax_need_a_scope(tab: Browser, kind: str) -> None:
    row = tab.post(PREVIEW, {"content": HEADER + f"a;;{kind};1\n"}).json()["rows"][0]
    assert "portee" in row["errors"][0]


def test_placeholders_and_duplicates_match_the_owner(tab: Browser) -> None:
    common = _placeholder(tab, "Transport", "Parking")
    own = _placeholder(tab, "Transport", "Parking", owner=2)
    content = (
        "libelle;categorie;type;montant;portee;personne\n"
        "Parking;Transport;EXPENSE;5;INDIVIDUAL;Sam\n"
        "Parking;Transport;EXPENSE;5;INDIVIDUAL;Alex\n"
        "Parking;Transport;EXPENSE;7;;\n"
    )
    first = tab.post(PREVIEW, {"content": content}).json()
    assert [row["replaces_line_id"] for row in first["rows"]] == [own, None, common]
    assert first["duplicate_count"] == 0
    assert tab.post(CONFIRM, {"content": content}).status_code == 200
    again = tab.post(PREVIEW, {"content": content}).json()
    assert again["valid"]
    assert again["duplicate_count"] == 3
    assert again["rows"][0]["duplicates_line_id"] == own


def test_odd_spaces_are_normalised_and_forbidden_characters_reported(tab: Browser) -> None:
    content = (
        HEADER + 'Carte\u00a0de\u202fbus;Transport;EXPENSE;1\u00a0000\n"a\tb";Transport;EXPENSE;1\n'
    )
    good, bad = tab.post(PREVIEW, {"content": content}).json()["rows"]
    assert (good["label"], good["amount_cents"], good["errors"]) == ("Carte de bus", 100_000, [])
    assert len(bad["errors"]) == 1
    assert "caractères interdits" in bad["errors"][0]
    body = {"box_id": 5, "name": "a\tb", "amount_cents": 1}
    assert "caractères interdits" in tab.post("/api/lines", body).json()["title"]


def test_header_and_error_caps(tab: Browser) -> None:
    wide = "libelle;categorie;type;montant" + ";" * 61 + "\n"
    assert "64 colonnes" in tab.post(PREVIEW, {"content": wide}).json()["errors"][0]
    data = tab.post(PREVIEW, {"content": HEADER + "a;Transport;EXPENSE;x\n" * 80}).json()
    assert sum(len(row["errors"]) for row in data["rows"]) == 50
    assert len(data["rows"]) == 50
    assert not data["valid"]
    assert "interrompue" in data["errors"][0]


def test_import_fills_the_default_placeholders(empty_world: World) -> None:
    setup = {
        "members": [
            {"name": "Alex", "color": "#2563eb", "password": ALEX_PASSWORD},
            {"name": "Sam", "color": "#dc2626", "password": SAM_PASSWORD},
        ]
    }
    with empty_world.browser() as tab:
        assert tab.post("/api/setup", setup).status_code == 201
        assert tab.login().status_code == 200
        before = sum(len(box["lines"]) for box in _budget(tab)["boxes"])
        content = VALID
        result = tab.post(CONFIRM, {"content": content, "create_missing_boxes": True}).json()
        after = sum(len(box["lines"]) for box in result["budget"]["boxes"])
    assert result["replaced_count"] == 4
    assert after - before == result["imported_count"] - 4
    salaries = _box(result["budget"], "Revenus")["lines"][:2]
    assert [line["amount_cents"] for line in salaries] == [300_000, 200_000]
