from typing import Any

from foyer.services import defaults
from tests.conftest import ALEX_PASSWORD, Browser, World

SETUP = {
    "members": [
        {"name": "Alex", "color": "#2563eb", "password": ALEX_PASSWORD},
        {"name": "Sam", "color": "#dc2626", "password": "lantern-orchid-quarry-vessel-91"},
    ]
}


def _first_launch(tab: Browser) -> dict[str, Any]:
    assert tab.post("/api/setup", SETUP).status_code == 201
    assert tab.login().status_code == 200
    return tab.get("/api/budget").json()


def test_default_lines_are_all_zero(empty_world: World) -> None:
    with empty_world.browser() as tab:
        data = _first_launch(tab)
    boxes = {box["name"]: box for box in data["boxes"]}
    assert set(defaults.DEFAULT_LINES) == set(boxes)
    assert all(box["lines"] for box in boxes.values())
    lines = [line for box in boxes.values() for line in box["lines"]]
    assert {line["amount_cents"] for line in lines} == {0}
    assert all(share["amount_cents"] == 0 for line in lines for share in line["shares"])
    assert [(line["name"], line["owner_id"]) for line in boxes["Revenus"]["lines"]] == [
        ("Salaire Alex", 1),
        ("Salaire Sam", 2),
        ("Autres revenus", None),
    ]
    assert boxes["Logement"]["lines"][2]["frequency"] == "annual"
    assert data["household"]["remainder_cents"] == 0
    assert data["household"]["status"] == "green"
    assert all(pie["total_cents"] == 0 and pie["slices"] == [] for pie in data["pies"])
    assert data["largest_lines"] == []


def test_deleted_default_lines_stay_deleted_after_restart(empty_world: World) -> None:
    with empty_world.browser() as tab:
        data = _first_launch(tab)
        removed = data["boxes"][0]["lines"][0]["id"]
        assert tab.delete(f"/api/lines/{removed}").status_code == 200
        before = tab.get("/api/budget").json()
    empty_world.clock.advance(days=2)
    with empty_world.browser() as tab:
        tab.login()
        assert tab.get("/api/budget").json() == before


def test_zero_fixed_split_is_valid(empty_world: World) -> None:
    with empty_world.browser() as tab:
        line = _first_launch(tab)["boxes"][2]["lines"][0]
        shares = [{"member_id": member, "amount_cents": 0} for member in (1, 2)]
        response = tab.patch(
            f"/api/lines/{line['id']}", {"split_mode": "fixed", "fixed_shares": shares}
        )
        assert response.status_code == 200, response.text
        assert response.json()["budget"]["boxes"][2]["lines"][0]["fixed_shares"] == shares


def test_renaming_a_member_follows_untouched_placeholders(empty_world: World) -> None:
    with empty_world.browser() as tab:
        lines = {
            line["name"]: line["id"] for box in _first_launch(tab)["boxes"] for line in box["lines"]
        }
        edits: tuple[tuple[str, dict[str, Any]], ...] = (
            ("Mobile Alex", {"name": "Forfait Alex"}),
            ("Mutuelle Alex", {"amount_cents": 4200}),
        )
        for label, body in edits:
            assert tab.patch(f"/api/lines/{lines[label]}", body).status_code == 200
        assert tab.patch("/api/members/1", {"name": "Camille"}).status_code == 200
        data = tab.get("/api/budget").json()
        names = {line["id"]: line["name"] for box in data["boxes"] for line in box["lines"]}
        assert names[lines["Salaire Alex"]] == "Salaire Camille"
        assert names[lines["Épargne Alex"]] == "Épargne Camille"
        assert names[lines["Salaire Sam"]] == "Salaire Sam"
        assert names[lines["Mobile Alex"]] == "Forfait Alex"
        assert names[lines["Mutuelle Alex"]] == "Mutuelle Alex"


def test_default_box_colors_are_distinct(empty_world: World) -> None:
    with empty_world.browser() as tab:
        colors = {box["name"]: box["color"] for box in _first_launch(tab)["boxes"]}
    assert len(set(colors.values())) == len(colors)
    assert colors["Logement"] == "indigo"
    assert colors["Alimentation"] == "green"
    assert colors["Transport"] == "orange"
    assert colors["Loisirs & sorties"] == "violet"
    assert colors["Vacances"] == "pink"
    assert colors["Abonnements & télécom"] == "blue"
    assert colors["Cadeaux"] == "amber"
    assert colors["Santé"] == "lime"
