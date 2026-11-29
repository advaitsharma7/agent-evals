"""Compare two runs: per-task flips, suite-level change and cost/latency deltas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from agent_evals.storage import RunSummary
from agent_evals.summary import TaskSummary

DiffKind = Literal[
    "regressed", "fixed", "degraded", "improved", "unchanged", "added", "removed", "unscored"
]

_EPSILON = 1e-9


class TaskDiff(BaseModel):
    """How one task's pass rate moved between two runs.

    ``regressed`` / ``fixed`` are flips across the pass threshold (a task counts as
    passing when its pass rate is at least the threshold, 50% by default). Smaller
    movements that do not cross it are ``degraded`` / ``improved``. ``unscored`` means a
    side has no scored attempts at all (every attempt errored).
    """

    task_id: str
    kind: DiffKind
    base_rate: float | None = None
    head_rate: float | None = None

    @property
    def delta(self) -> float | None:
        if self.base_rate is None or self.head_rate is None:
            return None
        return self.head_rate - self.base_rate


def classify(
    base: TaskSummary | None, head: TaskSummary | None, pass_threshold: float = 0.5
) -> TaskDiff:
    if base is None and head is not None:
        return TaskDiff(task_id=head.id, kind="added", head_rate=head.pass_rate)
    if head is None and base is not None:
        return TaskDiff(task_id=base.id, kind="removed", base_rate=base.pass_rate)
    if base is None or head is None:
        raise ValueError("at least one side of a task diff is required")
    b, h = base.pass_rate, head.pass_rate
    if b is None or h is None:
        return TaskDiff(task_id=base.id, kind="unscored", base_rate=b, head_rate=h)
    kind: DiffKind
    if b >= pass_threshold > h:
        kind = "regressed"
    elif h >= pass_threshold > b:
        kind = "fixed"
    elif h < b - _EPSILON:
        kind = "degraded"
    elif h > b + _EPSILON:
        kind = "improved"
    else:
        kind = "unchanged"
    return TaskDiff(task_id=base.id, kind=kind, base_rate=b, head_rate=h)


def diff_tasks(
    base: list[TaskSummary], head: list[TaskSummary], pass_threshold: float = 0.5
) -> list[TaskDiff]:
    """Diffs for every task in either run: head's order first, then removed tasks."""
    base_by_id = {t.id: t for t in base}
    head_by_id = {t.id: t for t in head}
    diffs = [classify(base_by_id.get(t.id), t, pass_threshold) for t in head]
    diffs += [classify(t, None, pass_threshold) for t in base if t.id not in head_by_id]
    return diffs


class Comparison(BaseModel):
    """Result of comparing a base run with a head run."""

    base_id: str
    head_id: str
    base_rate: float | None
    head_rate: float | None
    base_ci: tuple[float, float]
    head_ci: tuple[float, float]
    base_errors: int
    head_errors: int
    latency_p50_ms: tuple[float | None, float | None] = (None, None)
    latency_p95_ms: tuple[float | None, float | None] = (None, None)
    total_cost_usd: tuple[float | None, float | None] = (None, None)
    total_tokens: tuple[int, int] = (0, 0)
    tasks: list[TaskDiff]

    @property
    def rate_delta(self) -> float | None:
        if self.base_rate is None or self.head_rate is None:
            return None
        return self.head_rate - self.base_rate

    @property
    def intervals_overlap(self) -> bool:
        """True when the two Wilson intervals overlap.

        Overlap means the change is within what chance alone could produce at this
        sample size (a conservative reading: non-overlap is sufficient for a real
        change, overlap is not proof of none).
        """
        return self.base_ci[0] <= self.head_ci[1] and self.head_ci[0] <= self.base_ci[1]

    @staticmethod
    def change(pair: tuple[float | None, float | None] | tuple[int, int]) -> float | None:
        """``head - base`` for a (base, head) pair, ``None`` if either side is missing."""
        base, head = pair
        if base is None or head is None:
            return None
        return head - base

    def of_kind(self, *kinds: DiffKind) -> list[TaskDiff]:
        return [d for d in self.tasks if d.kind in kinds]


def compare_runs(base: RunSummary, head: RunSummary, pass_threshold: float = 0.5) -> Comparison:
    """Compare ``head`` against ``base`` (the run being checked against the baseline)."""
    return Comparison(
        base_id=base.run_id,
        head_id=head.run_id,
        base_rate=base.stats.pass_rate,
        head_rate=head.stats.pass_rate,
        base_ci=(base.stats.ci_low, base.stats.ci_high),
        head_ci=(head.stats.ci_low, head.stats.ci_high),
        base_errors=base.stats.errors,
        head_errors=head.stats.errors,
        latency_p50_ms=(base.stats.latency_p50_ms, head.stats.latency_p50_ms),
        latency_p95_ms=(base.stats.latency_p95_ms, head.stats.latency_p95_ms),
        total_cost_usd=(base.stats.total_cost_usd, head.stats.total_cost_usd),
        total_tokens=(
            base.stats.total_input_tokens + base.stats.total_output_tokens,
            head.stats.total_input_tokens + head.stats.total_output_tokens,
        ),
        tasks=diff_tasks(base.stats.tasks, head.stats.tasks, pass_threshold),
    )
