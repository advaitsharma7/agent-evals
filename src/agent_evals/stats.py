"""Statistics for pass rates over repeated, nondeterministic attempts."""

from __future__ import annotations

import math

Z_95 = 1.959963984540054


def wilson_interval(successes: int, trials: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion (95% by default).

    Unlike the normal approximation it stays inside [0, 1] and behaves sensibly for
    small samples and proportions near 0 or 1. With no trials nothing is known, so the
    interval is the whole range.
    """
    if trials < 0 or not 0 <= successes <= trials:
        raise ValueError(f"need 0 <= successes <= trials, got {successes}/{trials}")
    if trials == 0:
        return (0.0, 1.0)
    p = successes / trials
    z2 = z * z
    denominator = 1 + z2 / trials
    centre = (p + z2 / (2 * trials)) / denominator
    margin = z * math.sqrt(p * (1 - p) / trials + z2 / (4 * trials * trials)) / denominator
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def _check_sample(n: int, c: int, k: int) -> None:
    if not 0 <= c <= n:
        raise ValueError(f"need 0 <= correct <= attempts, got {c}/{n}")
    if not 1 <= k <= n:
        raise ValueError(f"k must satisfy 1 <= k <= attempts ({n}), got {k}")


def pass_at_k(n: int, c: int, k: int) -> float:
    """Probability that at least one of ``k`` attempts passes.

    The unbiased estimator from the HumanEval paper: with ``c`` of ``n`` attempts
    passing, ``1 - C(n-c, k) / C(n, k)``.
    """
    _check_sample(n, c, k)
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def pass_hat_k(n: int, c: int, k: int) -> float:
    """Probability that all ``k`` attempts pass (often written pass^k).

    Unbiased estimate ``C(c, k) / C(n, k)``: the reliability measure for agents that
    must work every time, not just once.
    """
    _check_sample(n, c, k)
    return math.comb(c, k) / math.comb(n, k)


def percentile(values: list[float], q: float) -> float | None:
    """The ``q``-th percentile (0-100) by linear interpolation; ``None`` for no data."""
    if not 0 <= q <= 100:
        raise ValueError(f"percentile must be between 0 and 100, got {q}")
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * q / 100
    lower = math.floor(position)
    upper = math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)
