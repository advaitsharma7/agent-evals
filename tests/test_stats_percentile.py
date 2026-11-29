import pytest
from hypothesis import given
from hypothesis import strategies as st

from agent_evals.stats import percentile


def test_median_of_odd_and_even_lengths() -> None:
    assert percentile([3, 1, 2], 50) == 2
    assert percentile([1, 2, 3, 4], 50) == 2.5


def test_interpolates_between_points() -> None:
    assert percentile([10, 20], 95) == pytest.approx(19.5)
    assert percentile(list(range(1, 101)), 95) == pytest.approx(95.05)


def test_extremes() -> None:
    assert percentile([5, 1, 9], 0) == 1
    assert percentile([5, 1, 9], 100) == 9


def test_single_value_and_no_values() -> None:
    assert percentile([7], 95) == 7
    assert percentile([], 50) is None


def test_out_of_range_percentile_rejected() -> None:
    with pytest.raises(ValueError, match="between 0 and 100"):
        percentile([1], 101)


@given(
    st.lists(st.floats(min_value=0, max_value=1e6), min_size=1, max_size=50),
    st.floats(min_value=0, max_value=100),
)
def test_percentile_stays_within_data_range(values: list[float], q: float) -> None:
    result = percentile(values, q)
    assert result is not None
    assert min(values) - 1e-9 <= result <= max(values) + 1e-9
