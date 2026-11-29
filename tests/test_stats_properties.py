from hypothesis import given
from hypothesis import strategies as st

from agent_evals.stats import wilson_interval


@st.composite
def counts(draw: st.DrawFn) -> tuple[int, int]:
    trials = draw(st.integers(min_value=1, max_value=10_000))
    return draw(st.integers(min_value=0, max_value=trials)), trials


@given(counts())
def test_wilson_interval_is_ordered_and_within_unit_range(pair: tuple[int, int]) -> None:
    successes, trials = pair
    low, high = wilson_interval(successes, trials)
    assert 0.0 <= low <= high <= 1.0


@given(counts())
def test_wilson_interval_contains_the_observed_rate(pair: tuple[int, int]) -> None:
    successes, trials = pair
    low, high = wilson_interval(successes, trials)
    assert low - 1e-12 <= successes / trials <= high + 1e-12


@given(counts())
def test_wilson_interval_is_symmetric_under_swapping_outcomes(pair: tuple[int, int]) -> None:
    successes, trials = pair
    low, high = wilson_interval(successes, trials)
    flipped_low, flipped_high = wilson_interval(trials - successes, trials)
    assert abs((1 - high) - flipped_low) < 1e-9
    assert abs((1 - low) - flipped_high) < 1e-9


@given(st.integers(min_value=1, max_value=2000), st.integers(min_value=0, max_value=100))
def test_wilson_interval_never_widens_with_more_data_at_same_rate(base: int, rate_pct: int) -> None:
    trials = 100
    successes = rate_pct
    small = wilson_interval(successes, trials)
    large = wilson_interval(successes * 4, trials * 4)
    assert (large[1] - large[0]) <= (small[1] - small[0]) + 1e-12
