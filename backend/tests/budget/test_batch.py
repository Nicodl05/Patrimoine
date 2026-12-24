"""Simulation and batch apply."""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import select

from foyer.db.models import Base
from tests.budget.test_api import ALEX, add, box, budget, names
from tests.conftest import Browser, World


@pytest.fixture
def tab(browser: Browser) -> Iterator[Browser]:
    assert browser.login().status_code == 200
    yield browser


def dump(world: World) -> dict[str, list[tuple[Any, ...]]]:
    with world.maker() as maker, maker() as db:
        return {
            table.name: sorted((tuple(row) for row in db.execute(select(table))), key=repr)
            for table in Base.metadata.sorted_tables
        }


def simulate(tab: Browser, operations: list[dict[str, Any]], **extra: Any) -> Any:
    return tab.post("/api/budget/simulate", {"operations": operations, **extra})


def apply(tab: Browser, operations: list[dict[str, Any]]) -> Any:
    return tab.post("/api/budget/apply", {"operations": operations})


def line(temp_id: int, box_id: int, amount: int = 1000, **over: Any) -> dict[str, Any]:
    data = {"box_id": box_id, "name": "Essai", "amount_cents": amount} | over
    return {"op": "line.create", "temp_id": temp_id, "data": data}


def scenario(tab: Browser) -> list[dict[str, Any]]:
    """Every kind of operation, on new and existing items."""
    kept = add(tab, "Alimentation", 5000)
    doomed = add(tab, "Transport", 700)
    data = budget(tab)
    food, transport, leisure = (
        box(data, name)["id"] for name in ("Alimentation", "Transport", "Loisirs & sorties")
    )
    order = [-1, -2, *(b["id"] for b in data["boxes"] if b["id"] != transport)]
    return [
        {"op": "box.create", "temp_id": -1, "data": {"name": "Projet"}},
        {"op": "box.update", "id": -1, "data": {"name": "Voyage"}},
        line(-1, -1, 2500),
        {"op": "line.update", "id": -1, "data": {"amount_cents": 3000}},
        {"op": "line.update", "id": kept, "data": {"box_id": -1}},
        {"op": "box.duplicate", "id": -1, "temp_id": -2},
        {"op": "line.delete", "id": doomed},
        {"op": "box.delete", "id": transport},
        {"op": "box.delete", "id": leisure, "lines": "move", "target_box_id": food},
        {"op": "box.reorder", "box_ids": [i for i in order if i != leisure]},
    ]


def test_simulate_changes_nothing(world: World, tab: Browser) -> None:
    operations = scenario(tab)
    before = dump(world)
    response = simulate(tab, operations)
    assert response.status_code == 200, response.text
    assert dump(world) == before
    data = response.json()
    assert names(data)[:2] == ["Voyage", "Voyage (copie)"]
    assert "Transport" not in names(data)
    voyage, copy = box(data, "Voyage"), box(data, "Voyage (copie)")
    assert (voyage["id"], copy["id"]) == (-1, -2)
    assert voyage["monthly_cents"] == copy["monthly_cents"] == 8000
    assert -1 in [item["id"] for item in voyage["lines"]]
    assert all(item["id"] < 0 and item["box_id"] == -2 for item in copy["lines"])


def test_copied_lines_can_be_targeted(world: World, tab: Browser) -> None:
    operations = scenario(tab)
    copy = box(simulate(tab, operations).json(), "Voyage (copie)")
    ids = [item["id"] for item in copy["lines"]]
    operations += [{"op": "line.delete", "id": i} for i in ids]
    assert box(simulate(tab, operations).json(), "Voyage (copie)")["lines"] == []
    # Ids do not depend on what else exists in the database.
    add(tab, "Santé", 100)
    response = apply(tab, operations[:9] + operations[10:])
    assert response.status_code == 200, response.text
    assert box(response.json(), "Voyage (copie)")["lines"] == []


def test_apply_matches_simulation(tab: Browser) -> None:
    operations = scenario(tab)
    simulated = simulate(tab, operations).json()
    response = apply(tab, operations)
    assert response.status_code == 200, response.text
    applied = response.json()
    assert applied == budget(tab)
    assert names(applied) == names(simulated)
    assert applied["household"] == simulated["household"]
    assert all(b["id"] > 0 and all(i["id"] > 0 for i in b["lines"]) for b in applied["boxes"])


def test_simulate_member_view(tab: Browser) -> None:
    food = box(budget(tab), "Alimentation")["id"]
    response = simulate(tab, [line(-1, food, 1000)], member=ALEX)
    assert response.json()["household"]["spending_cents"] == 500
    assert simulate(tab, [], member=99).status_code == 404


@pytest.mark.parametrize("call", [simulate, apply])
def test_deleted_target_applies_nothing(world: World, tab: Browser, call: Any) -> None:
    gone = add(tab, "Alimentation", 100)
    food = box(budget(tab), "Alimentation")["id"]
    assert tab.delete(f"/api/lines/{gone}").status_code == 200
    before = dump(world)
    response = call(tab, [line(-1, food), {"op": "line.update", "id": gone, "data": {}}])
    assert response.status_code == 409
    assert response.json()["operation_index"] == 1
    assert "supprimé" in response.json()["title"]
    assert dump(world) == before


@pytest.mark.parametrize(
    ("operation", "status"),
    [
        ({"op": "line.delete", "id": -5}, 409),
        ({"op": "box.delete", "id": 1}, 409),
        ({"op": "box.create", "temp_id": -1, "data": {"name": " "}}, 422),
        ({"op": "box.create", "temp_id": 3, "data": {"name": "A"}}, 422),
        ({"op": "line.create", "temp_id": -9, "data": {"box_id": 1}}, 422),
        ({"op": "box.reorder", "box_ids": [1]}, 422),
        ({"op": "line.reorder", "box_id": 1, "line_ids": [99]}, 422),
        ({"op": "line.reorder", "box_id": 999, "line_ids": []}, 409),
        ({"op": "line.reorder", "box_id": 1, "line_ids": [-5]}, 409),
        ({"op": "nope"}, 422),
    ],
)
def test_invalid_operation(world: World, tab: Browser, operation: Any, status: int) -> None:
    first = {"op": "box.create", "temp_id": -7, "data": {"name": "A"}}
    before = dump(world)
    response = apply(tab, [first, operation])
    assert response.status_code == status, response.text
    assert response.json()["operation_index"] == 1
    assert dump(world) == before


def test_reused_temp_id(tab: Browser) -> None:
    create = {"op": "box.create", "temp_id": -1, "data": {"name": "A"}}
    response = simulate(tab, [create, create])
    assert response.status_code == 422
    assert response.json()["fields"] == ["body.operations.1.temp_id"]


def test_limits_and_csrf(tab: Browser) -> None:
    food = box(budget(tab), "Alimentation")["id"]
    many = [line(-i, food, note="x" * 200) for i in range(1, 501)]
    assert simulate(tab, many).status_code == 200  # above the ordinary body limit
    assert simulate(tab, [*many, line(-501, food)]).status_code == 422
    for path in ("/api/budget/simulate", "/api/budget/apply"):
        response = tab.post(path, {"operations": []}, headers={"X-CSRF-Token": "wrong"})
        assert response.status_code == 403


@pytest.mark.parametrize("call", [simulate, apply])
def test_reorder_lines_with_temporary_ids(world: World, tab: Browser, call: Any) -> None:
    old = add(tab, "Alimentation", 100)
    food = box(budget(tab), "Alimentation")["id"]
    before = dump(world)
    operations = [
        line(-1, food, 200),
        {"op": "line.reorder", "box_id": food, "line_ids": [-1, old]},
        line(-2, food, 300),
    ]
    response = call(tab, operations)
    assert response.status_code == 200, response.text
    lines = box(response.json(), "Alimentation")["lines"]
    assert [item["amount_cents"] for item in lines] == [200, 100, 300]
    assert (dump(world) == before) is (call is simulate)
