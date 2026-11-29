import math

from hypothesis import given
from hypothesis import strategies as st

from agent_evals.stats import pass_at_k, pass_hat_k, wilson_interval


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


@given(st.integers(min_value=0, max_value=100))
def test_wilson_interval_narrows_with_more_data_at_same_rate(successes: int) -> None:
    small = wilson_interval(successes, 100)
    large = wilson_interval(successes * 4, 400)
    assert (large[1] - large[0]) <= (small[1] - small[0]) + 1e-12


@st.composite
def samples(draw: st.DrawFn) -> tuple[int, int, int]:
    n = draw(st.integers(min_value=1, max_value=40))
    c = draw(st.integers(min_value=0, max_value=n))
    k = draw(st.integers(min_value=1, max_value=n))
    return n, c, k


@given(samples())
def test_pass_metrics_are_probabilities(sample: tuple[int, int, int]) -> None:
    n, c, k = sample
    assert 0.0 <= pass_at_k(n, c, k) <= 1.0
    assert 0.0 <= pass_hat_k(n, c, k) <= 1.0


@given(samples())
def test_all_k_pass_never_exceeds_at_least_one_passes(sample: tuple[int, int, int]) -> None:
    n, c, k = sample
    assert pass_hat_k(n, c, k) <= pass_at_k(n, c, k) + 1e-12


@given(samples())
def test_pass_at_k_is_monotone_in_k_and_pass_hat_k_is_antitone(
    sample: tuple[int, int, int],
) -> None:
    n, c, k = sample
    if k < n:
        assert pass_at_k(n, c, k + 1) >= pass_at_k(n, c, k) - 1e-12
        assert pass_hat_k(n, c, k + 1) <= pass_hat_k(n, c, k) + 1e-12


@given(samples())
def test_pass_at_k_matches_brute_force_complement(sample: tuple[int, int, int]) -> None:
    n, c, k = sample
    # probability that a random k-subset contains no passing attempt
    none_pass = math.comb(n - c, k) / math.comb(n, k)
    assert math.isclose(pass_at_k(n, c, k), 1 - none_pass, abs_tol=1e-12)
