from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from foyer.domain import investments as rules

holdings = st.builds(
    rules.Holding,
    type=st.sampled_from(rules.TYPES),
    owner=st.sampled_from([0, 1, None]),
    value_cents=st.integers(0, 10**11),
    monthly_contribution_cents=st.integers(0, 10**9),
)


@given(st.lists(holdings, max_size=12))
def test_every_view_adds_up_to_the_total(items: list[rules.Holding]) -> None:
    result = rules.breakdown(items)
    for parts in (result.members, result.by_owner, [value for _, value in result.by_type]):
        assert sum(part.value_cents for part in parts) == result.total.value_cents
        assert (
            sum(part.monthly_contribution_cents for part in parts)
            == result.total.monthly_contribution_cents
        )


def test_remaining_cent_goes_to_the_first_member() -> None:
    result = rules.breakdown(
        [rules.Holding("livret", None, 101, 1), rules.Holding("livret", None, 2, 0)]
    )
    assert [part.value_cents for part in result.members] == [52, 51]
    assert [part.monthly_contribution_cents for part in result.members] == [1, 0]


def test_series_carries_the_last_value_across_years() -> None:
    histories = [
        [(date(2025, 11, 30), 100), (date(2026, 1, 1), 300), (date(2026, 1, 31), 250)],
        [(date(2025, 12, 15), 40)],
    ]
    series = rules.monthly_series(histories, date(2026, 2, 1))
    assert [(point.month, point.total_cents) for point in series] == [
        ("2025-11", 100),
        ("2025-12", 140),
        ("2026-01", 290),
        ("2026-02", 290),
    ]


@pytest.mark.parametrize("histories", [[], [[]]])
def test_series_without_history_is_empty(histories: list[rules.History]) -> None:
    assert rules.monthly_series(histories, date(2026, 2, 1)) == []


def allocations(keys: tuple[str, ...]) -> st.SearchStrategy[dict[str, int]]:
    """Allocations totalling at most 100 %."""
    return st.dictionaries(st.sampled_from(keys), st.integers(0, 10_000 // len(keys)))


allocated = st.builds(
    rules.Holding,
    type=st.just("other"),
    owner=st.sampled_from([0, 1, None]),
    value_cents=st.integers(0, 10**11),
    monthly_contribution_cents=st.just(0),
    zones=allocations(rules.ZONES),
    asset_classes=allocations(rules.ASSET_CLASSES),
)


@given(st.lists(allocated, max_size=8))
def test_exposures_add_up_to_the_cent(items: list[rules.Holding]) -> None:
    result = rules.breakdown(items)
    for total, exposure in zip(
        (result.total, *result.members), (result.exposure, *result.member_exposure), strict=True
    ):
        for slices in (exposure.by_zone, exposure.by_asset_class):
            assert sum(item.value_cents for item in slices) == total.value_cents
            assert all(item.value_cents > 0 for item in slices)


def test_largest_remainder() -> None:
    assert rules.apportion(100, [1, 1, 1]) == [34, 33, 33]
    assert rules.apportion(10, [1, 2, 4]) == [1, 3, 6]
    assert rules.apportion(0, [0, 0]) == [0, 0]


def test_unallocated_part_is_reported() -> None:
    item = rules.Holding("pea", None, 1_001, 0, zones={"usa": 5_000})
    result = rules.breakdown([item])
    assert [(s.key, s.value_cents) for s in result.exposure.by_zone] == [
        ("usa", 501),
        ("unassigned", 500),
    ]
    assert [(s.key, s.share_bp) for s in result.exposure.by_asset_class] == [("unassigned", 10_000)]
    assert [s.value_cents for s in result.member_exposure[1].by_zone] == [250, 250]
