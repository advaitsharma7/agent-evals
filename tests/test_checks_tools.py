from agent_evals.checks.base import CheckContext, CheckResult, run_check
from agent_evals.checks.tools import is_subset
from agent_evals.models import AgentResult, CheckSpec, Task, ToolCall


async def run(check_type: str, calls: list[ToolCall], **params: object) -> CheckResult:
    task = Task(id="t", input="x", checks=[CheckSpec(type=check_type)])
    ctx = CheckContext(result=AgentResult(tool_calls=calls), task=task)
    return await run_check(CheckSpec(type=check_type, params=params), ctx)


def call(name: str, **arguments: object) -> ToolCall:
    return ToolCall(name=name, arguments=arguments)


def test_is_subset_nested_mappings() -> None:
    assert is_subset({"a": {"b": 1}}, {"a": {"b": 1, "c": 2}, "d": 3})
    assert not is_subset({"a": {"b": 2}}, {"a": {"b": 1}})
    assert not is_subset({"a": 1}, {})


def test_is_subset_lists_must_match_exactly() -> None:
    assert is_subset([1, {"x": 1}], [1, {"x": 1, "y": 2}])
    assert not is_subset([1], [1, 2])


async def test_tool_called_by_name() -> None:
    assert (await run("tool_called", [call("lookup_order")], name="lookup_order")).passed


async def test_tool_called_lists_what_was_seen_on_failure() -> None:
    result = await run("tool_called", [call("search")], name="lookup_order")
    assert result.status == "fail"
    assert "saw: search" in result.reason


async def test_tool_called_with_no_calls_at_all() -> None:
    assert "no tools" in (await run("tool_called", [], name="x")).reason


async def test_tool_called_argument_subset() -> None:
    calls = [call("lookup_order", order_id="A1", verbose=True)]
    assert (
        await run("tool_called", calls, name="lookup_order", arguments={"order_id": "A1"})
    ).passed
    wrong = await run("tool_called", calls, name="lookup_order", arguments={"order_id": "B2"})
    assert wrong.status == "fail"
    assert "matched" in wrong.reason


async def test_tool_called_min_times() -> None:
    calls = [call("search", q="a"), call("search", q="b")]
    assert (await run("tool_called", calls, name="search", min_times=2)).passed
    assert not (await run("tool_called", calls, name="search", min_times=3)).passed


async def test_tool_not_called_passes_when_absent() -> None:
    assert (await run("tool_not_called", [call("search")], name="send_email")).passed


async def test_tool_not_called_fails_with_count() -> None:
    calls = [call("send_email"), call("send_email")]
    result = await run("tool_not_called", calls, name="send_email")
    assert result.status == "fail"
    assert "2 time(s)" in result.reason


async def test_max_tool_calls_boundary() -> None:
    calls = [call("a"), call("b")]
    assert (await run("max_tool_calls", calls, value=2)).passed
    assert not (await run("max_tool_calls", calls, value=1)).passed
    assert (await run("max_tool_calls", [], value=0)).passed
