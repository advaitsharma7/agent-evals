import pytest
from pydantic import BaseModel

from agent_evals.checks.base import (
    _REGISTRY,
    CheckConfigError,
    CheckContext,
    CheckResult,
    StrictParams,
    failed,
    get_check,
    passed,
    register,
    run_check,
    validate_spec,
)
from agent_evals.models import AgentResult, CheckSpec, Task


class _Params(StrictParams):
    word: str


@pytest.fixture
def scratch_registry():
    before = dict(_REGISTRY)
    yield
    _REGISTRY.clear()
    _REGISTRY.update(before)


def _ctx(output: str = "hello") -> CheckContext:
    task = Task(id="t", input="x", checks=[CheckSpec(type="demo")])
    return CheckContext(result=AgentResult(output=output), task=task)


async def test_register_and_run(scratch_registry: None) -> None:
    @register("demo_word", _Params)
    def demo(ctx: CheckContext, params: BaseModel) -> CheckResult:
        assert isinstance(params, _Params)
        return passed("found") if params.word in ctx.result.output else failed("missing")

    ok = await run_check(CheckSpec(type="demo_word", params={"word": "ell"}), _ctx())
    assert ok.status == "pass"
    assert ok.check == "demo_word"


async def test_exceptions_become_error_results(scratch_registry: None) -> None:
    @register("boom", StrictParams)
    def boom(ctx: CheckContext, params: BaseModel) -> CheckResult:
        raise RuntimeError("kaput")

    result = await run_check(CheckSpec(type="boom"), _ctx())
    assert result.status == "error"
    assert "kaput" in result.reason


async def test_async_checks_are_awaited(scratch_registry: None) -> None:
    @register("later", StrictParams)
    async def later(ctx: CheckContext, params: BaseModel) -> CheckResult:
        return passed("async ok")

    assert (await run_check(CheckSpec(type="later"), _ctx())).reason == "async ok"


def test_duplicate_registration_is_rejected(scratch_registry: None) -> None:
    register("dup", StrictParams)(lambda ctx, params: passed())
    with pytest.raises(ValueError, match="already registered"):
        register("dup", StrictParams)(lambda ctx, params: passed())


def test_unknown_check_suggests_close_match(scratch_registry: None) -> None:
    register("contains", StrictParams)(lambda ctx, params: passed())
    with pytest.raises(CheckConfigError, match="Did you mean 'contains'"):
        get_check("contian")


def test_invalid_params_are_reported(scratch_registry: None) -> None:
    register("needs_word", _Params)(lambda ctx, params: passed())
    with pytest.raises(CheckConfigError, match="needs_word.*word"):
        validate_spec(CheckSpec(type="needs_word", params={}))
    with pytest.raises(CheckConfigError, match="wrod"):
        validate_spec(CheckSpec(type="needs_word", params={"word": "x", "wrod": "y"}))
