"""Compare two runs: per-task flips, suite-level change and cost/latency deltas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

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
