from agent_evals.checks.base import CheckContext, CheckResult, run_check
from agent_evals.models import AgentResult, CheckSpec, Task


async def run(check_type: str, output: str, **params: object) -> CheckResult:
    task = Task(id="t", input="x", checks=[CheckSpec(type=check_type)])
    ctx = CheckContext(result=AgentResult(output=output), task=task)
    return await run_check(CheckSpec(type=check_type, params=params), ctx)


async def test_json_valid_accepts_objects_and_scalars() -> None:
    assert (await run("json_valid", '{"a": 1}')).passed
    assert (await run("json_valid", "[1, 2]")).passed
    assert (await run("json_valid", " 3 ")).passed


async def test_json_valid_rejects_prose_with_position() -> None:
    result = await run("json_valid", "Sure! here is the JSON: {}")
    assert result.status == "fail"
    assert "line 1" in result.reason


async def test_json_valid_rejects_empty_output() -> None:
    assert (await run("json_valid", "")).status == "fail"


async def test_json_valid_unwraps_code_fence_by_default() -> None:
    fenced = '```json\n{"ok": true}\n```'
    assert (await run("json_valid", fenced)).passed
    assert not (await run("json_valid", fenced, strip_code_fence=False)).passed
