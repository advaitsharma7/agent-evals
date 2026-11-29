from agent_evals.checks.base import CheckContext, CheckResult, run_check
from agent_evals.models import AgentResult, CheckSpec, Task


async def run(check_type: str, result: AgentResult, **params: object) -> CheckResult:
    task = Task(id="t", input="x", checks=[CheckSpec(type=check_type)])
    ctx = CheckContext(result=result, task=task)
    return await run_check(CheckSpec(type=check_type, params=params), ctx)


async def test_max_latency_pass_and_fail() -> None:
    assert (await run("max_latency_ms", AgentResult(latency_ms=100), value=200)).passed
    over = await run("max_latency_ms", AgentResult(latency_ms=250), value=200)
    assert over.status == "fail"
    assert "250 ms" in over.reason


async def test_max_latency_boundary_is_inclusive() -> None:
    assert (await run("max_latency_ms", AgentResult(latency_ms=200), value=200)).passed


async def test_max_latency_without_measurement_is_error() -> None:
    assert (await run("max_latency_ms", AgentResult(), value=200)).status == "error"


async def test_latency_limit_must_be_positive() -> None:
    assert (await run("max_latency_ms", AgentResult(latency_ms=1), value=0)).status == "error"
