"""Aggregate attempt records into per-task and per-run statistics."""

from __future__ import annotations

from collections import defaultdict

from pydantic import BaseModel, Field

from agent_evals.results import AttemptRecord
from agent_evals.stats import pass_at_k, pass_hat_k, percentile, wilson_interval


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


class TagSummary(BaseModel):
    """Pooled results for all tasks carrying one tag."""

    tag: str
    tasks: int
    passes: int
    fails: int
    errors: int
    pass_rate: float | None
    ci_low: float
    ci_high: float


def summarize_tags(tasks: list[TaskSummary]) -> list[TagSummary]:
    """Per-tag breakdown, sorted by tag name. A task counts toward each of its tags."""
    by_tag: dict[str, list[TaskSummary]] = defaultdict(list)
    for task in tasks:
        for tag in task.tags:
            by_tag[tag].append(task)
    summaries = []
    for tag in sorted(by_tag):
        group = by_tag[tag]
        passes = sum(t.passes for t in group)
        fails = sum(t.fails for t in group)
        scored = passes + fails
        low, high = wilson_interval(passes, scored)
        summaries.append(
            TagSummary(
                tag=tag,
                tasks=len(group),
                passes=passes,
                fails=fails,
                errors=sum(t.errors for t in group),
                pass_rate=passes / scored if scored else None,
                ci_low=low,
                ci_high=high,
            )
        )
    return summaries


class Stats(BaseModel):
    """Suite-level statistics for one run.

    ``pass_rate`` pools every scored attempt, with a Wilson 95% interval. Repeats of
    the same task are not independent samples of "the agent", so treat the interval as
    a lower bound on the real uncertainty (see the README's limitations).
    ``task_mean_pass_rate`` weights each task equally regardless of its repeats.
    Latency covers every attempt that has a measurement. Token and cost totals sum only
    attempts whose adapter reported usage (``usage_reported_attempts``); the cost total
    is ``None`` when no attempt reported a cost.
    """

    attempts: int
    passes: int
    fails: int
    errors: int
    pass_rate: float | None
    ci_low: float
    ci_high: float
    task_mean_pass_rate: float | None
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    usage_reported_attempts: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float | None = None
    tasks: list[TaskSummary] = Field(default_factory=list)
    tags: list[TagSummary] = Field(default_factory=list)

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
    latencies = [a.result.latency_ms for a in attempts if a.result.latency_ms is not None]
    usages = [a.result.usage for a in attempts if a.result.usage is not None]
    costs = [u.cost_usd for u in usages if u.cost_usd is not None]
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
        latency_p50_ms=percentile(latencies, 50),
        latency_p95_ms=percentile(latencies, 95),
        usage_reported_attempts=len(usages),
        total_input_tokens=sum(u.input_tokens or 0 for u in usages),
        total_output_tokens=sum(u.output_tokens or 0 for u in usages),
        total_cost_usd=sum(costs) if costs else None,
        tasks=tasks,
        tags=summarize_tags(tasks),
    )
