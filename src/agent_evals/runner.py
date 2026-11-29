"""Run a suite against an agent and score every attempt."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

from agent_evals.agents.base import Agent
from agent_evals.checks.base import CheckContext, CheckResult, run_check
from agent_evals.judges.base import Judge
from agent_evals.models import AgentInput, AgentResult, Suite, Task
from agent_evals.results import AttemptRecord, derive_status

ProgressCallback = Callable[[int, int, AttemptRecord], None]


async def score(task: Task, result: AgentResult, judge: Judge | None) -> list[CheckResult]:
    """Evaluate all of a task's checks against one agent result."""
    ctx = CheckContext(result=result, task=task, judge=judge)
    return [await run_check(spec, ctx) for spec in task.checks]


async def invoke(agent: Agent, agent_input: AgentInput, timeout_s: float) -> AgentResult:
    """Call the agent once, enforcing a timeout and filling in measured latency.

    A timeout or an exception escaping an adapter becomes ``AgentResult.error``.
    """
    started = time.perf_counter()
    try:
        result = await asyncio.wait_for(agent.run(agent_input), timeout=timeout_s)
    except TimeoutError:
        result = AgentResult(error=f"timed out after {timeout_s:g}s")
    except Exception as exc:
        result = AgentResult(error=f"{type(exc).__name__}: {exc}")
    if result.latency_ms is None:
        result = result.model_copy(update={"latency_ms": (time.perf_counter() - started) * 1000})
    return result


async def run_attempt(
    task: Task,
    repeat: int,
    agent: Agent,
    judge: Judge | None,
    timeout_s: float,
    retries: int = 0,
    retry_delay_s: float = 0.0,
    seed: int | None = None,
) -> AttemptRecord:
    """Run one attempt, retrying only when the adapter reports an error.

    A failed check is a real result and is never retried. Delay between retries
    doubles each time, starting at ``retry_delay_s``. With a base ``seed``, attempt
    ``n`` of every task gets seed ``seed + n``, so repeats differ but runs reproduce.
    """
    agent_input = AgentInput(
        task_id=task.id,
        messages=task.messages(),
        context=task.context,
        seed=None if seed is None else seed + repeat,
        attempt=repeat,
    )
    tries = 1
    result = await invoke(agent, agent_input, timeout_s)
    while result.error is not None and tries <= retries:
        await asyncio.sleep(retry_delay_s * 2 ** (tries - 1))
        tries += 1
        result = await invoke(agent, agent_input, timeout_s)
    checks = [] if result.error is not None else await score(task, result, judge)
    return AttemptRecord(
        task_id=task.id,
        repeat=repeat,
        tags=task.tags,
        status=derive_status(result, checks),
        checks=checks,
        result=result,
        tries=tries,
        seed=agent_input.seed,
    )


async def run_suite(
    suite: Suite,
    agent: Agent,
    judge: Judge | None = None,
    concurrency: int = 4,
    retries: int = 0,
    retry_delay_s: float = 0.0,
    seed: int | None = None,
    on_attempt: ProgressCallback | None = None,
) -> list[AttemptRecord]:
    """Run every task ``repeats`` times and return the scored attempts.

    At most ``concurrency`` attempts are in flight at once. The returned list is in
    suite order (task order, then repeat) regardless of completion order.
    ``on_attempt(done, total, record)`` is called as each attempt finishes.
    """
    if concurrency < 1:
        raise ValueError("concurrency must be at least 1")
    if retries < 0:
        raise ValueError("retries must not be negative")
    semaphore = asyncio.Semaphore(concurrency)
    total = sum(suite.repeats_for(task) for task in suite.tasks)
    done = 0

    async def limited(task: Task, repeat: int) -> AttemptRecord:
        async with semaphore:
            record = await run_attempt(
                task, repeat, agent, judge, suite.timeout_for(task), retries, retry_delay_s, seed
            )
        nonlocal done
        done += 1
        if on_attempt is not None:
            on_attempt(done, total, record)
        return record

    jobs = [
        limited(task, repeat) for task in suite.tasks for repeat in range(suite.repeats_for(task))
    ]
    return list(await asyncio.gather(*jobs))
