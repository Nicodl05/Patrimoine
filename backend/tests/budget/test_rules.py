import pytest
from hypothesis import given
from hypothesis import strategies as st

from foyer.domain import budget as rules

cents = st.integers(min_value=0, max_value=10**11)


def line(amount: int, **over: object) -> rules.Line:
    values: dict[str, object] = {
        "id": 1,
        "box_id": 1,
        "kind": None,
        "name": "x",
        "amount_cents": amount,
        "frequency": "monthly",
        "owner": None,
    }
    return rules.Line(**(values | over))  # type: ignore[arg-type]


def test_spec_control_example() -> None:
    assert rules.split(10001, "income", (300_000, 200_000)) == (6001, 4000)
    assert rules.split(10001, "equal") == (5001, 5000)


@pytest.mark.parametrize(
    ("amount", "frequency", "expected"),
    [
        (93000, "quarterly", 31000),
        (100, "quarterly", 33),
        (200, "quarterly", 67),
        (96000, "annual", 8000),
        (6, "annual", 1),
        (5, "annual", 0),
        (12345, "monthly", 12345),
    ],
)
def test_monthly_equivalent(amount: int, frequency: rules.Frequency, expected: int) -> None:
    assert rules.monthly_cents(amount, frequency) == expected


@pytest.mark.parametrize(
    ("incomes", "expected"),
    [((0, 0), (51, 50)), ((0, 10), (0, 101)), ((10, 0), (101, 0)), ((1, 2), (34, 67))],
)
def test_income_split_edges(incomes: rules.Pair, expected: rules.Pair) -> None:
    assert rules.split(101, "income", incomes) == expected


@pytest.mark.parametrize("fixed", [None, (60, 30), (110, -10)])
def test_invalid_fixed_shares(fixed: rules.Pair | None) -> None:
    with pytest.raises(rules.SplitError):
        rules.split(100, "fixed", fixed=fixed)


def test_fixed_error_is_clear_french() -> None:
    with pytest.raises(rules.SplitError) as error:
        rules.split(123456, "fixed", fixed=(1, 2))
    assert str(error.value) == (
        "La somme des montants fixes (0,03\u00a0€) doit être égale "
        "au montant mensuel (1\u202f234,56\u00a0€)"
    )


@given(total=cents, first=cents, second=cents, mode=st.sampled_from(["equal", "income"]))
def test_shares_sum_to_total(total: int, first: int, second: int, mode: rules.SplitMode) -> None:
    a, b = rules.split(total, mode, (first, second))
    assert a + b == total
    assert a >= 0 <= b
    if mode == "equal":
        assert a - b in (0, 1)


@given(
    st.lists(
        st.tuples(
            cents,
            st.sampled_from(["monthly", "quarterly", "annual"]),
            st.sampled_from([None, 0, 1]),
            st.sampled_from(["equal", "income"]),
            st.sampled_from([None, "income", "tax", "housing", "saving"]),
        ),
        max_size=20,
    )
)
def test_household_is_exactly_the_lines(rows: list[tuple[object, ...]]) -> None:
    lines = [
        line(amount, frequency=frequency, owner=owner, split_mode=mode, kind=kind)  # type: ignore[arg-type]
        for amount, frequency, owner, mode, kind in rows
    ]
    (first, second), household = rules.totals(lines)
    signed = sum(
        (1 if item.kind == "income" else -1)
        * rules.monthly_cents(item.amount_cents, item.frequency)
        for item in lines
    )
    assert household.remainder_cents == signed
    assert first.remainder_cents + second.remainder_cents == signed


def test_member_remainder() -> None:
    lines = [
        line(300_000, kind="income", owner=0),
        line(200_000, kind="income", owner=1),
        line(50_000, kind="income", owner=1, counts_in_split=False),
        line(20_000, kind="tax", owner=0),
        line(10_000, owner=1),
        line(10001, split_mode="income"),
        line(100_000, kind="housing"),
        line(30_000, kind="saving", owner=0),
    ]
    assert rules.split_basis(lines) == (300_000, 200_000)
    (alex, sam), household = rules.totals(lines)
    assert alex.remainder_cents == 300_000 - 20_000 - 6001 - 50_000 - 30_000
    assert sam.remainder_cents == 250_000 - 10_000 - 4000 - 50_000
    assert (alex.common_spending_cents, sam.personal_spending_cents) == (56_001, 10_000)
    assert household.remainder_cents == alex.remainder_cents + sam.remainder_cents


@pytest.mark.parametrize(
    ("remainder", "income", "expected"),
    [
        (-1, 1000, "red"),
        (0, 1000, "orange"),
        (49, 1000, "orange"),
        (50, 1000, "green"),
        (0, 0, "green"),
        (-1, 0, "red"),
    ],
)
def test_status(remainder: int, income: int, expected: str) -> None:
    assert rules.status(remainder, income) == expected


@pytest.mark.parametrize(
    ("remainder", "expected"),
    [(-1, "negative"), (0, "low"), (14_999, "low"), (15_000, "ok")],
)
def test_remainder_level(remainder: int, expected: str) -> None:
    lines = [
        line(100_000, kind="income", owner=0),
        line(20_000, kind="tax", owner=0),
        line(30_000, kind="saving", owner=0),
        line(50_000 - remainder, owner=0),
    ]
    (first, _), household = rules.totals(lines)
    assert first.remainder_cents == household.remainder_cents == remainder
    assert first.remainder_level == household.remainder_level == expected


@pytest.mark.parametrize("count", [1, 9, 17, 40])
def test_pie_has_one_slice_per_box(count: int) -> None:
    boxes = [rules.BoxInfo(i, f"b{i}", "other", "gray") for i in range(1, count + 1)]
    total, result = rules.pie(boxes, {box.id: box.id * 101 for box in boxes})
    assert [item.box_id for item in result] == [box.id for box in reversed(boxes)]
    assert all(item.box_ids == (item.box_id,) for item in result)
    assert sum(item.amount_cents for item in result) == total
    assert sum(item.share_bp for item in result) == rules.FULL_BP


@pytest.mark.parametrize(
    ("amounts", "shares"),
    [
        ((1, 1, 1), [3334, 3333, 3333]),
        ((1,) * 16, [625] * 16),
        ((100_000, 1), [10_000, 0]),
    ],
)
def test_pie_shares_add_up(amounts: tuple[int, ...], shares: list[int]) -> None:
    boxes = [rules.BoxInfo(i, f"b{i}", "other", "gray") for i in range(len(amounts))]
    _, result = rules.pie(boxes, dict(enumerate(amounts)))
    assert [item.share_bp for item in result] == shares


def test_empty_pie() -> None:
    assert rules.pie([rules.BoxInfo(1, "a", "other", "gray")], {1: 0}) == (0, [])
    assert rules.share_bp(0, 0) == 0
