"""Run a suite end to end and store the result."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from agent_evals.agents.base import Agent
from agent_evals.judges.base import Judge
from agent_evals.models import Suite
from agent_evals.runinfo import config_hash, git_commit, make_run_id
from agent_evals.runner import ProgressCallback, run_suite
from agent_evals.storage import RunStore, RunSummary
from agent_evals.summary import summarize
from agent_evals.tracing import Tracer


def _unused_run_id(store: RunStore, run_id: str) -> str:
    candidate, counter = run_id, 2
    while store.run_dir(candidate).exists():
        candidate = f"{run_id}-{counter}"
        counter += 1
    return candidate


async def execute_run(
    suite: Suite,
    agent: Agent,
    agent_name: str,
    agent_config: dict[str, Any],
    store: RunStore,
    judge: Judge | None = None,
    judge_name: str | None = None,
    repo_path: str | None = None,
    concurrency: int = 4,
    retries: int = 0,
    retry_delay_s: float = 0.0,
    seed: int | None = None,
    on_attempt: ProgressCallback | None = None,
    tracer: Tracer | None = None,
) -> RunSummary:
    """Run ``suite``, write the run to ``store`` and return its summary."""
    created_at = datetime.now(UTC)
    suite_dump = suite.model_dump(mode="json")
    attempts = await run_suite(
        suite,
        agent,
        judge,
        concurrency=concurrency,
        retries=retries,
        retry_delay_s=retry_delay_s,
        seed=seed,
        on_attempt=on_attempt,
        tracer=tracer,
    )
    digest = config_hash(suite_dump, agent_config)
    summary = RunSummary(
        run_id=_unused_run_id(store, make_run_id(created_at, digest)),
        created_at=created_at.isoformat(timespec="seconds"),
        suite_name=suite.name,
        suite_hash=config_hash(suite_dump),
        agent_name=agent_name,
        agent_config=agent_config,
        git_commit=git_commit(repo_path),
        judge=judge_name,
        stats=summarize(attempts),
    )
    store.save(summary, attempts)
    return summary
