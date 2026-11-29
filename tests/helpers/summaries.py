"""Build RunSummary objects from compact descriptions of task outcomes."""

from tests.helpers.records import attempts

from agent_evals.models import AgentResult, Usage
from agent_evals.results import AttemptRecord
from agent_evals.storage import RunSummary
from agent_evals.summary import summarize


def run_summary(
    run_id: str, tasks: dict[str, str], extra: list[AttemptRecord] | None = None
) -> RunSummary:
    """``run_summary("r1", {"a": "ppp", "b": "f"})``."""
    records: list[AttemptRecord] = []
    for task_id, statuses in tasks.items():
        records += attempts(task_id, statuses)
    records += extra or []
    return RunSummary(
        run_id=run_id,
        created_at="2026-01-01T00:00:00+00:00",
        suite_name="demo",
        suite_hash="h",
        agent_name="agent",
        stats=summarize(records),
    )


def priced(task_id: str, latency_ms: float, cost_usd: float, tokens: int) -> AttemptRecord:
    return AttemptRecord(
        task_id=task_id,
        repeat=0,
        status="pass",
        result=AgentResult(
            output="x",
            latency_ms=latency_ms,
            usage=Usage(input_tokens=tokens, output_tokens=0, cost_usd=cost_usd),
        ),
    )
