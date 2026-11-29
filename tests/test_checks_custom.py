from agent_evals.checks.base import CheckContext, CheckResult, run_check
from agent_evals.models import AgentResult, CheckSpec, Task

H = "tests.helpers.user_checks"


async def run(path: str, output: str = "hi", **args: object) -> CheckResult:
    task = Task(id="t", input="x", checks=[CheckSpec(type="python")])
    ctx = CheckContext(result=AgentResult(output=output), task=task)
    return await run_check(CheckSpec(type="python", params={"path": path, "args": args}), ctx)


async def test_bool_function() -> None:
    assert (await run(f"{H}:non_empty", "hi")).passed
    assert (await run(f"{H}:non_empty", "  ")).status == "fail"


async def test_tuple_return_carries_reason_and_args() -> None:
    result = await run(f"{H}:length_at_most", "abcdef", limit=3)
    assert result.status == "fail"
    assert result.reason == "6 chars (limit 3)"


async def test_async_function() -> None:
    assert (await run(f"{H}:async_ok")).passed


async def test_wrong_return_type_is_error() -> None:
    result = await run(f"{H}:returns_garbage")
    assert result.status == "error"
    assert "str" in result.reason


async def test_user_exception_is_error_with_message() -> None:
    result = await run(f"{H}:explodes")
    assert result.status == "error"
    assert "user code bug" in result.reason


async def test_unimportable_path_is_error() -> None:
    result = await run("no_such_module:fn")
    assert result.status == "error"
    assert "no_such_module" in result.reason
