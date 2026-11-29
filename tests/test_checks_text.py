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


async def test_regex_matches_anywhere() -> None:
    assert (await run("regex", "ships in 30-day window", pattern=r"\d+-day")).passed


async def test_regex_failure_includes_pattern() -> None:
    result = await run("regex", "nothing", pattern=r"\d+")
    assert result.status == "fail"
    assert r"\d+" in result.reason


async def test_regex_flags() -> None:
    assert (await run("regex", "Hello", pattern="hello", flags=["i"])).passed
    assert not (await run("regex", "a\nb", pattern="a.b")).passed
    assert (await run("regex", "a\nb", pattern="a.b", flags=["s"])).passed
    assert (await run("regex", "x\nend", pattern="^end$", flags=["m"])).passed


async def test_regex_invalid_pattern_is_error_not_fail() -> None:
    result = await run("regex", "x", pattern="(unclosed")
    assert result.status == "error"
    assert "invalid regular expression" in result.reason


async def test_equals_strips_whitespace_by_default() -> None:
    assert (await run("equals", "  42\n", value="42")).passed


async def test_equals_is_exact_otherwise() -> None:
    result = await run("equals", "Forty two", value="forty two")
    assert result.status == "fail"
    assert "'forty two'" in result.reason


async def test_equals_normalization_options() -> None:
    assert (
        await run(
            "equals",
            "Hello,   World!",
            value="hello world",
            normalize=["lower", "collapse_whitespace", "strip_punctuation"],
        )
    ).passed


async def test_equals_empty_normalize_list_means_raw_comparison() -> None:
    assert not (await run("equals", " x", value="x", normalize=[])).passed
