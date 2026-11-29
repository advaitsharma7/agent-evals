"""Aggregate attempt records into per-task and per-run statistics."""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, Field

from agent_evals.results import AttemptRecord
from agent_evals.stats import pass_at_k, pass_hat_k


class TaskSummary(BaseModel):
    """Results of one task across its repeats.

    ``pass_rate`` is over scored attempts (pass + fail); attempts that ended in
    ``error`` are counted separately and never silently dropped.
    """

    id: str
    tags: list[str] = Field(default_factory=list)
    attempts: int
    passes: int
    fails: int
    errors: int
    pass_rate: float | None
    pass_at_k: dict[int, float] = Field(default_factory=dict)
    pass_hat_k: dict[int, float] = Field(default_factory=dict)

    @property
    def scored(self) -> int:
        return self.passes + self.fails


def summarize_task(task_id: str, attempts: list[AttemptRecord]) -> TaskSummary:
    passes = sum(1 for a in attempts if a.status == "pass")
    fails = sum(1 for a in attempts if a.status == "fail")
    errors = sum(1 for a in attempts if a.status == "error")
    scored = passes + fails
    ks = range(1, scored + 1)
    return TaskSummary(
        id=task_id,
        tags=attempts[0].tags if attempts else [],
        attempts=len(attempts),
        passes=passes,
        fails=fails,
        errors=errors,
        pass_rate=passes / scored if scored else None,
        pass_at_k={k: pass_at_k(scored, passes, k) for k in ks},
        pass_hat_k={k: pass_hat_k(scored, passes, k) for k in ks},
    )


def summarize_tasks(attempts: list[AttemptRecord]) -> list[TaskSummary]:
    """One summary per task, in first-seen (suite) order."""
    grouped: dict[str, list[AttemptRecord]] = defaultdict(list)
    for attempt in attempts:
        grouped[attempt.task_id].append(attempt)
    return [summarize_task(task_id, group) for task_id, group in grouped.items()]
