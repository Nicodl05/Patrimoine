from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import select

from foyer.db.models import BudgetLine
from tests.conftest import Browser, World

ALEX, SAM = 1, 2


@pytest.fixture
def tab(browser: Browser) -> Iterator[Browser]:
    assert browser.login().status_code == 200
    yield browser


def budget(tab: Browser) -> dict[str, Any]:
    response = tab.get("/api/budget")
    assert response.status_code == 200
    return response.json()


def box(data: dict[str, Any], name: str) -> dict[str, Any]:
    return next(item for item in data["boxes"] if item["name"] == name)


def names(data: dict[str, Any]) -> list[str]:
    return [item["name"] for item in data["boxes"]]


def add(tab: Browser, box_name: str, amount: int, **over: Any) -> int:
    body = {"box_id": box(budget(tab), box_name)["id"], "name": "Ligne", "amount_cents": amount}
    response = tab.post("/api/lines", body | over)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def shares(data: dict[str, Any], box_name: str, index: int = 0) -> list[int]:
    return [share["amount_cents"] for share in box(data, box_name)["lines"][index]["shares"]]


def test_default_boxes(tab: Browser) -> None:
    data = budget(tab)
    assert names(data) == [
        "Revenus",
        "Impôts",
        "Logement",
        "Alimentation",
        "Transport",
        "Abonnements & télécom",
        "Assurances",
        "Santé",
        "Loisirs & sorties",
        "Vacances",
        "Cadeaux",
        "Soins personnels",
        "Frais bancaires",
        "Autres",
        "Épargne",
    ]
    assert [b["special_kind"] for b in data["boxes"] if b["special_kind"]] == [
        "income",
        "tax",
        "housing",
        "saving",
    ]
    assert data["household"]["status"] == "green"
    assert [pie["scope"] for pie in data["pies"]] == ["household", "common", "member", "member"]


def test_summary(tab: Browser) -> None:
    add(tab, "Revenus", 300_000, owner_id=ALEX)
    add(tab, "Revenus", 200_000, owner_id=SAM)
    add(tab, "Alimentation", 10001, split_mode="income")
    add(tab, "Transport", 30_000, frequency="quarterly", owner_id=SAM)
    data = budget(tab)
    assert shares(data, "Alimentation") == [6001, 4000]
    assert shares(data, "Transport") == [0, 10_000]
    assert box(data, "Alimentation")["share_bp"] == 5000
    assert box(data, "Revenus")["share_bp"] is None
    assert data["household"]["spending_cents"] == 20_001
    assert data["household"]["remainder_cents"] == 500_000 - 20_001
    assert [t["remainder_cents"] for t in data["member_totals"]] == [293_999, 186_000]
    assert [pie["total_cents"] for pie in data["pies"]] == [20_001, 10_001, 6001, 14_000]
    assert [item["monthly_cents"] for item in data["largest_lines"]] == [10_001, 10_000]


def test_box_member_totals(tab: Browser) -> None:
    add(tab, "Revenus", 300_000, owner_id=ALEX)
    add(tab, "Revenus", 200_000, owner_id=SAM)
    add(tab, "Alimentation", 10_001, split_mode="income")
    add(tab, "Alimentation", 101)
    add(tab, "Alimentation", 30_000, frequency="quarterly", owner_id=SAM)
    for index in range(9):
        name = f"Petite {index}"
        assert tab.post("/api/boxes", {"name": name}).status_code == 201
        add(tab, name, 1)
    data = budget(tab)
    totals = {
        item["name"]: [(t["member_id"], t["amount_cents"]) for t in item["member_totals"]]
        for item in data["boxes"]
    }
    assert totals["Revenus"] == [(ALEX, 300_000), (SAM, 200_000)]
    assert totals["Alimentation"] == [(ALEX, 6052), (SAM, 14_050)]
    assert totals["Petite 8"] == [(ALEX, 1), (SAM, 0)]
    assert totals["Transport"] == [(ALEX, 0), (SAM, 0)]
    for item in data["boxes"]:
        assert sum(t["amount_cents"] for t in item["member_totals"]) == item["monthly_cents"]


def test_pies_take_every_outgoing_box(tab: Browser) -> None:
    add(tab, "Revenus", 500_000, owner_id=ALEX)
    names = [f"Box {index}" for index in range(15)]
    for index, name in enumerate(names):
        assert tab.post("/api/boxes", {"name": name}).status_code == 201
        add(tab, name, 1000 + index)
    for name in ("Impôts", "Logement", "Épargne"):
        add(tab, name, 50_000)
    add(tab, "Transport", 0)
    data = budget(tab)
    outgoing = {*names, "Impôts", "Logement", "Épargne"}
    total = sum(box(data, name)["monthly_cents"] for name in outgoing)
    for pie in data["pies"][:2]:  # household, then common
        assert {item["name"] for item in pie["slices"]} == outgoing
        assert pie["total_cents"] == total
    for pie in data["pies"]:
        assert len(pie["slices"]) == len(outgoing)
        assert sum(item["amount_cents"] for item in pie["slices"]) == pie["total_cents"]
        assert sum(item["share_bp"] for item in pie["slices"]) == 10_000


def test_patch_move_and_fixed_shares(tab: Browser) -> None:
    line_id = add(tab, "Alimentation", 1000)
    fixed = [{"member_id": SAM, "amount_cents": 300}, {"member_id": ALEX, "amount_cents": 700}]
    url = f"/api/lines/{line_id}"
    assert tab.patch(url, {"split_mode": "fixed", "fixed_shares": fixed}).status_code == 200
    assert shares(budget(tab), "Alimentation") == [700, 300]

    wrong = tab.patch(url, {"amount_cents": 2000})
    assert wrong.status_code == 422
    assert wrong.json()["title"].startswith("La somme des montants fixes")
    assert wrong.json()["fields"] == ["body.fixed_shares"]
    assert box(budget(tab), "Alimentation")["monthly_cents"] == 1000

    target = box(budget(tab), "Transport")["id"]
    assert tab.patch(url, {"box_id": target, "owner_id": SAM}).status_code == 200
    moved = box(budget(tab), "Transport")["lines"][0]
    assert (moved["split_mode"], moved["fixed_shares"]) == ("equal", None)
    assert tab.patch(url, {"owner_id": None}).status_code == 200
    assert shares(budget(tab), "Transport") == [500, 500]


@pytest.mark.parametrize(
    "change",
    [
        {"amount_cents": 1.5},
        {"amount_cents": "100"},
        {"amount_cents": -1},
        {"name": None},
        {"name": "  "},
        {"frequency": "weekly"},
        {"owner_id": 99},
        {"box_id": 999},
        {"split_mode": "fixed"},
        {"split_mode": "fixed", "fixed_shares": [{"member_id": 1, "amount_cents": 5}] * 2},
        {"note": "x" * 501},
        {"unknown": 1},
    ],
)
def test_rejected_line_changes(tab: Browser, change: dict[str, Any]) -> None:
    line_id = add(tab, "Alimentation", 1000)
    response = tab.patch(f"/api/lines/{line_id}", change)
    assert response.status_code in (404, 422), response.text
    assert box(budget(tab), "Alimentation")["monthly_cents"] == 1000


def test_line_delete_and_restore(tab: Browser) -> None:
    line_id = add(tab, "Alimentation", 1000)
    assert tab.delete(f"/api/lines/{line_id}").status_code == 200
    assert box(budget(tab), "Alimentation")["lines"] == []
    assert tab.patch(f"/api/lines/{line_id}", {"name": "x"}).status_code == 404
    assert tab.post(f"/api/lines/{line_id}/restore").status_code == 200
    assert box(budget(tab), "Alimentation")["monthly_cents"] == 1000
    assert tab.post("/api/lines/999/restore").status_code == 404


def test_box_create_update_reorder(tab: Browser) -> None:
    created = tab.post("/api/boxes", {"name": " Animaux ", "icon": "paw", "color": "teal"})
    assert created.status_code == 201
    box_id = created.json()["id"]
    assert names(created.json()["budget"])[-2:] == ["Animaux", "Épargne"]
    renamed = tab.patch(f"/api/boxes/{box_id}", {"name": "Chat"})
    assert box(renamed.json()["budget"], "Chat")["icon"] == "paw"
    assert tab.patch("/api/boxes/1", {"name": "Salaires"}).status_code == 200
    ids = [item["id"] for item in budget(tab)["boxes"]]
    assert tab.put("/api/boxes/order", {"box_ids": ids[::-1]}).status_code == 200
    assert [item["id"] for item in budget(tab)["boxes"]] == ids[::-1]
    assert tab.put("/api/boxes/order", {"box_ids": ids[1:]}).status_code == 422
    assert tab.post("/api/boxes", {"name": ""}).status_code == 422
    assert tab.post("/api/boxes", {"name": "a", "color": "#fff"}).status_code == 422


def test_duplicate(tab: Browser) -> None:
    add(tab, "Alimentation", 1000, note="n", is_provision=True)
    source = box(budget(tab), "Alimentation")
    response = tab.post(f"/api/boxes/{source['id']}/duplicate")
    assert response.status_code == 201
    data = response.json()["budget"]
    copy = box(data, "Alimentation (copie)")
    assert names(data).index(copy["name"]) == names(data).index("Alimentation") + 1
    assert copy["lines"][0]["note"] == "n"
    assert copy["lines"][0]["id"] != source["lines"][0]["id"]
    assert tab.post("/api/boxes/1/duplicate").status_code == 409


def test_special_box_cannot_be_deleted(tab: Browser) -> None:
    for item in budget(tab)["boxes"]:
        if item["special_kind"]:
            assert tab.delete(f"/api/boxes/{item['id']}?lines=delete").status_code == 409


@pytest.mark.parametrize("choice", ["move", "delete"])
def test_box_delete_and_undo(tab: Browser, choice: str) -> None:
    line_id = add(tab, "Alimentation", 1000)
    before = budget(tab)
    source = box(before, "Alimentation")["id"]
    target = box(before, "Transport")["id"]
    assert tab.delete(f"/api/boxes/{source}").status_code == 409
    query = f"lines={choice}" + (f"&target_box_id={target}" if choice == "move" else "")
    assert tab.delete(f"/api/boxes/{source}?{query}").status_code == 200
    after = budget(tab)
    assert "Alimentation" not in names(after)
    assert after["household"]["spending_cents"] == (1000 if choice == "move" else 0)
    if choice == "delete":
        assert tab.post(f"/api/lines/{line_id}/restore").status_code == 409
    assert tab.post(f"/api/boxes/{source}/restore").status_code == 200
    assert budget(tab) == before


def test_delete_needs_a_valid_target(tab: Browser) -> None:
    add(tab, "Alimentation", 1000)
    source = box(budget(tab), "Alimentation")["id"]
    for query in ("lines=move", f"lines=move&target_box_id={source}"):
        assert tab.delete(f"/api/boxes/{source}?{query}").status_code == 422


def test_old_deletions_are_purged(world: World) -> None:
    with world.browser() as tab:
        tab.login()
        line_id = add(tab, "Alimentation", 1000)
        source = box(budget(tab), "Alimentation")["id"]
        assert tab.delete(f"/api/boxes/{source}?lines=delete").status_code == 200
    world.clock.advance(days=2)
    with world.browser() as tab:
        tab.login()
        assert tab.post(f"/api/boxes/{source}/restore").status_code == 404
        assert tab.post(f"/api/lines/{line_id}/restore").status_code == 404


def test_writes_require_csrf(tab: Browser) -> None:
    tab.csrf = "wrong"
    assert tab.post("/api/boxes", {"name": "a"}).status_code == 403
    assert tab.delete("/api/lines/1").status_code == 403


@pytest.mark.parametrize(
    ("source", "target"),
    [("Alimentation", "Revenus"), ("Revenus", "Impôts"), ("Épargne", "Logement")],
)
def test_lines_cannot_change_nature(tab: Browser, source: str, target: str) -> None:
    line_id = add(tab, source, 1000)
    before = budget(tab)
    response = tab.patch(f"/api/lines/{line_id}", {"box_id": box(before, target)["id"]})
    assert response.status_code == 409
    assert budget(tab) == before


def test_box_deletion_cannot_move_lines_to_another_nature(tab: Browser) -> None:
    add(tab, "Alimentation", 1000)
    before = budget(tab)
    source, target = box(before, "Alimentation")["id"], box(before, "Épargne")["id"]
    response = tab.delete(f"/api/boxes/{source}?lines=move&target_box_id={target}")
    assert response.status_code == 409
    assert budget(tab) == before


def test_move_into_a_filled_box_appends_and_undo_keeps_its_lines(tab: Browser) -> None:
    moved = add(tab, "Alimentation", 1000)
    kept = add(tab, "Logement", 2000)
    before = budget(tab)
    source, target = box(before, "Alimentation")["id"], box(before, "Logement")["id"]
    assert tab.delete(f"/api/boxes/{source}?lines=move&target_box_id={target}").status_code == 200
    assert [line["id"] for line in box(budget(tab), "Logement")["lines"]] == [kept, moved]
    assert tab.post(f"/api/boxes/{source}/restore").status_code == 200
    after = budget(tab)
    for name, line_id in (("Alimentation", moved), ("Logement", kept)):
        assert [line["id"] for line in box(after, name)["lines"]] == [line_id]
    assert after["household"] == before["household"]


@pytest.mark.parametrize("what", ["line", "box"])
def test_undo_expires_without_restart(tab: Browser, world: World, what: str) -> None:
    line_id = add(tab, "Alimentation", 1000)
    source = box(budget(tab), "Alimentation")["id"]
    url = f"/api/lines/{line_id}" if what == "line" else f"/api/boxes/{source}"
    assert tab.delete(f"{url}?lines=delete").status_code == 200
    world.clock.advance(hours=24)
    assert tab.login().status_code == 200  # the first session idles out
    assert tab.post(f"{url}/restore").status_code == 409


def test_purge_after_a_move_keeps_the_moved_lines(world: World) -> None:
    with world.browser() as tab:
        tab.login()
        add(tab, "Alimentation", 1000)
        data = budget(tab)
        source, target = box(data, "Alimentation")["id"], box(data, "Transport")["id"]
        url = f"/api/boxes/{source}?lines=move&target_box_id={target}"
        assert tab.delete(url).status_code == 200
    world.clock.advance(days=2)
    with world.browser() as tab:
        tab.login()
        assert box(budget(tab), "Transport")["monthly_cents"] == 1000
        assert tab.post(f"/api/boxes/{source}/restore").status_code == 404
    with world.maker() as maker, maker() as db:
        assert db.scalars(select(BudgetLine.undo_box_id)).all() == [None]


def reorder(tab: Browser, box_id: int, line_ids: list[int], **extra: Any) -> Any:
    path = f"/api/budget/boxes/{box_id}/lines/reorder"
    return tab.post(path, {"line_ids": line_ids}, **extra)


def line_ids(data: dict[str, Any], name: str) -> list[int]:
    return [item["id"] for item in box(data, name)["lines"]]


def test_line_reorder(tab: Browser) -> None:
    first = add(tab, "Alimentation", 100)
    mine = add(tab, "Alimentation", 200, owner_id=ALEX)
    last = add(tab, "Alimentation", 300)
    food = box(budget(tab), "Alimentation")["id"]
    response = reorder(tab, food, [last, mine, first])
    assert response.status_code == 200, response.text
    assert line_ids(response.json()["budget"], "Alimentation") == [last, mine, first]
    member = tab.get(f"/api/budget?member={ALEX}").json()
    assert line_ids(member, "Alimentation") == [last, mine, first]
    added = add(tab, "Alimentation", 400)
    assert line_ids(budget(tab), "Alimentation") == [last, mine, first, added]
    moved = add(tab, "Santé", 500)
    assert tab.patch(f"/api/lines/{moved}", {"box_id": food}).status_code == 200
    assert line_ids(budget(tab), "Alimentation") == [last, mine, first, added, moved]


def test_rejected_line_reorder(tab: Browser) -> None:
    first, second = add(tab, "Alimentation", 100), add(tab, "Alimentation", 200)
    other = add(tab, "Santé", 300)
    food = box(budget(tab), "Alimentation")["id"]
    for wrong in ([first], [first, first], [first, second, other], [first, other]):
        response = reorder(tab, food, wrong)
        assert response.status_code == 422, wrong
        assert "chaque ligne de la box" in response.json()["title"]
    assert reorder(tab, 999, []).status_code == 404
    headers = {"X-CSRF-Token": "wrong"}
    assert reorder(tab, food, [second, first], headers=headers).status_code == 403
    assert line_ids(budget(tab), "Alimentation") == [first, second]


def test_remainder_level_in_every_view(tab: Browser) -> None:
    add(tab, "Revenus", 14_999, owner_id=ALEX)
    for data in (
        budget(tab),
        tab.get(f"/api/budget?member={ALEX}").json(),
        tab.post("/api/budget/simulate", {"operations": []}).json(),
    ):
        assert data["household"]["remainder_level"] == "low"
        assert data["member_totals"][0]["remainder_level"] == "low"
