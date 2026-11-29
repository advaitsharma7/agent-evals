"""Builders for attempt records used by statistics, storage and compare tests."""

from agent_evals.models import AgentResult, Usage
from agent_evals.results import AttemptRecord, AttemptStatus


def attempt(
    task_id: str,
    status: AttemptStatus = "pass",
    repeat: int = 0,
    tags: list[str] | None = None,
    latency_ms: float | None = None,
    usage: Usage | None = None,
) -> AttemptRecord:
    return AttemptRecord(
        task_id=task_id,
        repeat=repeat,
        tags=tags or [],
        status=status,
        result=AgentResult(output="x", latency_ms=latency_ms, usage=usage),
    )


def attempts(task_id: str, statuses: str, tags: list[str] | None = None) -> list[AttemptRecord]:
    """``attempts("t", "ppf")`` -> pass, pass, fail. ``e`` is an adapter error."""
    names: dict[str, AttemptStatus] = {"p": "pass", "f": "fail", "e": "error"}
    return [attempt(task_id, names[ch], i, tags) for i, ch in enumerate(statuses)]
