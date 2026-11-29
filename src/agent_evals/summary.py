"""Aggregate attempt records into per-task and per-run statistics."""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, Field

from agent_evals.results import AttemptRecord
from agent_evals.stats import pass_at_k, pass_hat_k, wilson_interval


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


class Stats(BaseModel):
    """Suite-level statistics for one run.

    ``pass_rate`` pools every scored attempt, with a Wilson 95% interval. Repeats of
    the same task are not independent samples of "the agent", so treat the interval as
    a lower bound on the real uncertainty (see the README's limitations).
    ``task_mean_pass_rate`` weights each task equally regardless of its repeats.
    """

    attempts: int
    passes: int
    fails: int
    errors: int
    pass_rate: float | None
    ci_low: float
    ci_high: float
    task_mean_pass_rate: float | None
    tasks: list[TaskSummary] = Field(default_factory=list)

    @property
    def scored(self) -> int:
        return self.passes + self.fails


def summarize(attempts: list[AttemptRecord]) -> Stats:
    tasks = summarize_tasks(attempts)
    passes = sum(t.passes for t in tasks)
    fails = sum(t.fails for t in tasks)
    errors = sum(t.errors for t in tasks)
    scored = passes + fails
    low, high = wilson_interval(passes, scored)
    task_rates = [t.pass_rate for t in tasks if t.pass_rate is not None]
    return Stats(
        attempts=len(attempts),
        passes=passes,
        fails=fails,
        errors=errors,
        pass_rate=passes / scored if scored else None,
        ci_low=low,
        ci_high=high,
        task_mean_pass_rate=sum(task_rates) / len(task_rates) if task_rates else None,
        tasks=tasks,
    )
