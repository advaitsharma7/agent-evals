from agent_evals.checks.base import CheckContext, CheckResult, run_check
from agent_evals.models import AgentResult, CheckSpec, Task, Usage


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


async def test_max_tokens_sums_input_and_output() -> None:
    result = AgentResult(usage=Usage(input_tokens=60, output_tokens=40))
    assert (await run("max_tokens", result, value=100)).passed
    over = await run("max_tokens", result, value=99)
    assert over.status == "fail"
    assert "100 tokens" in over.reason


async def test_max_tokens_without_usage_is_error() -> None:
    assert (await run("max_tokens", AgentResult(), value=10)).status == "error"
    no_tokens = AgentResult(usage=Usage(cost_usd=0.1))
    assert (await run("max_tokens", no_tokens, value=10)).status == "error"


async def test_max_cost_pass_fail_and_missing() -> None:
    result = AgentResult(usage=Usage(cost_usd=0.02))
    assert (await run("max_cost_usd", result, value=0.05)).passed
    assert (await run("max_cost_usd", result, value=0.01)).status == "fail"
    assert (await run("max_cost_usd", AgentResult(), value=0.01)).status == "error"
