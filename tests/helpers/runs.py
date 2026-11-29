"""A small stored-run fixture with passes, failures and an adapter error."""

from agent_evals.checks.base import CheckResult
from agent_evals.models import AgentResult
from agent_evals.results import AttemptRecord
from agent_evals.storage import RunSummary
from agent_evals.summary import summarize


def sample_run() -> tuple[RunSummary, list[AttemptRecord]]:
    records = [
        AttemptRecord(
            task_id="order-status",
            repeat=0,
            tags=["orders"],
            status="pass",
            checks=[CheckResult(check="contains", status="pass", reason="ok")],
            result=AgentResult(output="Order A1001 is shipped.", latency_ms=12),
        ),
        AttemptRecord(
            task_id="order-status",
            repeat=1,
            tags=["orders"],
            status="fail",
            checks=[
                CheckResult(check="contains", status="fail", reason="output is missing 'shipped'")
            ],
            result=AgentResult(output="I <b>cannot</b> find `that` | order.", latency_ms=20),
        ),
        AttemptRecord(
            task_id="flaky",
            repeat=0,
            status="error",
            result=AgentResult(error="HTTP 503 from agent"),
        ),
        AttemptRecord(
            task_id="solid",
            repeat=0,
            status="pass",
            checks=[CheckResult(check="regex", status="pass")],
            result=AgentResult(output="fine"),
        ),
    ]
    summary = RunSummary(
        run_id="20260101T000000Z-abc123",
        created_at="2026-01-01T00:00:00+00:00",
        suite_name="demo",
        suite_hash="h",
        agent_name="toy",
        git_commit="a" * 40,
        stats=summarize(records),
    )
    return summary, records
