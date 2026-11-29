"""Run a suite against an agent and score every attempt."""

from __future__ import annotations

import asyncio

from agent_evals.agents.base import Agent
from agent_evals.checks.base import CheckContext, CheckResult, run_check
from agent_evals.judges.base import Judge
from agent_evals.models import AgentInput, AgentResult, Suite, Task
from agent_evals.results import AttemptRecord, derive_status


async def score(task: Task, result: AgentResult, judge: Judge | None) -> list[CheckResult]:
    """Evaluate all of a task's checks against one agent result."""
    ctx = CheckContext(result=result, task=task, judge=judge)
    return [await run_check(spec, ctx) for spec in task.checks]


async def run_attempt(task: Task, repeat: int, agent: Agent, judge: Judge | None) -> AttemptRecord:
    agent_input = AgentInput(
        task_id=task.id, messages=task.messages(), context=task.context, attempt=repeat
    )
    result = await agent.run(agent_input)
    checks = [] if result.error is not None else await score(task, result, judge)
    return AttemptRecord(
        task_id=task.id,
        repeat=repeat,
        tags=task.tags,
        status=derive_status(result, checks),
        checks=checks,
        result=result,
    )


async def run_suite(
    suite: Suite, agent: Agent, judge: Judge | None = None, concurrency: int = 4
) -> list[AttemptRecord]:
    """Run every task ``repeats`` times and return the scored attempts.

    At most ``concurrency`` attempts are in flight at once. The returned list is in
    suite order (task order, then repeat) regardless of completion order.
    """
    if concurrency < 1:
        raise ValueError("concurrency must be at least 1")
    semaphore = asyncio.Semaphore(concurrency)

    async def limited(task: Task, repeat: int) -> AttemptRecord:
        async with semaphore:
            return await run_attempt(task, repeat, agent, judge)

    jobs = [
        limited(task, repeat) for task in suite.tasks for repeat in range(suite.repeats_for(task))
    ]
    return list(await asyncio.gather(*jobs))
