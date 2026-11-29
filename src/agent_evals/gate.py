"""CI gate: decide whether a run is acceptably close to a baseline."""

from __future__ import annotations

from dataclasses import dataclass, field

from agent_evals.compare import Comparison, compare_runs
from agent_evals.storage import RunSummary

_TOLERANCE = 1e-9


@dataclass(frozen=True)
class GateResult:
    """Verdict plus a human-readable reason for every violated rule."""

    passed: bool
    reasons: list[str] = field(default_factory=list)
    comparison: Comparison | None = None


def evaluate_gate(
    baseline: RunSummary,
    head: RunSummary,
    max_drop: float = 0.05,
    fail_on_regressed_task: bool = False,
    allow_errors: bool = False,
) -> GateResult:
    """Fail when the suite pass rate fell by more than ``max_drop`` (absolute, 0-1).

    With ``fail_on_regressed_task`` it also fails if any single task flipped from
    passing to failing, even when the suite-level drop is small: one important task
    breaking can hide inside a healthy average.
    """
    if not 0 <= max_drop <= 1:
        raise ValueError(f"max_drop must be between 0 and 1, got {max_drop}")
    comparison = compare_runs(baseline, head)
    reasons: list[str] = []
    if comparison.base_rate is not None:
        if comparison.head_rate is None:
            reasons.append("head run has no scored attempts (every attempt errored)")
        else:
            drop = comparison.base_rate - comparison.head_rate
            if drop > max_drop + _TOLERANCE:
                reasons.append(
                    f"pass rate fell {drop:.1%} ({comparison.base_rate:.1%} -> "
                    f"{comparison.head_rate:.1%}), more than the allowed {max_drop:.1%}"
                )
    if head.stats.errors and not allow_errors:
        reasons.append(
            f"{head.stats.errors} attempt(s) ended in error and are not scored "
            "(use --allow-errors to ignore)"
        )
    if fail_on_regressed_task:
        regressed = comparison.of_kind("regressed")
        if regressed:
            names = ", ".join(d.task_id for d in regressed)
            reasons.append(f"{len(regressed)} task(s) regressed from passing to failing: {names}")
    return GateResult(passed=not reasons, reasons=reasons, comparison=comparison)
