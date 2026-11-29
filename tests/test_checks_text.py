from agent_evals.checks.base import CheckContext, run_check
from agent_evals.models import AgentResult, CheckSpec, Task


def ctx(output: str) -> CheckContext:
    task = Task(id="t", input="x", checks=[CheckSpec(type="contains")])
    return CheckContext(result=AgentResult(output=output), task=task)


async def run(check_type: str, output: str, **params: object):
    return await run_check(CheckSpec(type=check_type, params=params), ctx(output))


async def test_contains_passes_when_present() -> None:
    assert (await run("contains", "Your order shipped", value="shipped")).passed


async def test_contains_fails_and_names_missing_text() -> None:
    result = await run("contains", "hello", value="refund")
    assert result.status == "fail"
    assert "'refund'" in result.reason


async def test_contains_list_requires_all() -> None:
    assert (await run("contains", "a b", value=["a", "b"])).passed
    assert not (await run("contains", "a", value=["a", "b"])).passed


async def test_contains_is_case_sensitive_by_default() -> None:
    assert not (await run("contains", "Shipped", value="shipped")).passed
    assert (await run("contains", "Shipped", value="shipped", case_sensitive=False)).passed


async def test_not_contains_passes_when_absent() -> None:
    assert (await run("not_contains", "all good", value="secret")).passed


async def test_not_contains_fails_on_any_match() -> None:
    result = await run("not_contains", "the secret is 42", value=["nope", "secret"])
    assert result.status == "fail"
    assert "'secret'" in result.reason


async def test_not_contains_case_insensitive() -> None:
    assert not (await run("not_contains", "SECRET", value="secret", case_sensitive=False)).passed
