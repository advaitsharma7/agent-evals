import pytest
from pydantic import ValidationError

from agent_evals.models import (
    AgentInput,
    AgentResult,
    CheckSpec,
    Message,
    Suite,
    SuiteDefaults,
    Task,
    ToolCall,
    Usage,
)


def test_usage_total_tokens_sums_available_fields() -> None:
    assert Usage(input_tokens=10, output_tokens=5).total_tokens == 15
    assert Usage(output_tokens=5).total_tokens == 5


def test_usage_total_tokens_none_when_nothing_reported() -> None:
    assert Usage(cost_usd=0.01).total_tokens is None


def test_agent_result_defaults_are_empty() -> None:
    result = AgentResult()
    assert result.output == ""
    assert result.tool_calls == []
    assert result.error is None


def test_tool_call_arguments_default_to_empty_dict() -> None:
    assert ToolCall(name="lookup").arguments == {}


def test_message_rejects_unknown_role() -> None:

    with pytest.raises(ValidationError):
        Message(role="robot", content="hi")  # type: ignore[arg-type]


def test_agent_input_text_is_last_user_message() -> None:

    agent_input = AgentInput(
        task_id="t",
        messages=[
            Message(role="user", content="first"),
            Message(role="assistant", content="ok"),
            Message(role="user", content="second"),
        ],
    )
    assert agent_input.text == "second"


def test_agent_input_text_empty_without_user_message() -> None:

    assert AgentInput(task_id="t", messages=[Message(role="system", content="x")]).text == ""


def _task(**overrides: object) -> Task:

    data: dict[str, object] = {
        "id": "t1",
        "input": "hello",
        "checks": [CheckSpec(type="contains", params={"value": "x"})],
    }
    data.update(overrides)
    return Task.model_validate(data)


def test_task_string_input_becomes_single_user_message() -> None:
    assert _task().messages() == [Message(role="user", content="hello")]


def test_task_requires_at_least_one_check() -> None:

    with pytest.raises(ValidationError):
        _task(checks=[])


def test_suite_defaults_apply_unless_task_overrides() -> None:

    suite = Suite(
        name="s",
        defaults=SuiteDefaults(repeats=3, timeout_s=10),
        tasks=[_task(id="a"), _task(id="b", repeats=5, timeout_s=2)],
    )
    a, b = suite.tasks
    assert (suite.repeats_for(a), suite.timeout_for(a)) == (3, 10)
    assert (suite.repeats_for(b), suite.timeout_for(b)) == (5, 2)


def _suite() -> Suite:
    return Suite(
        name="s",
        defaults=SuiteDefaults(repeats=3, timeout_s=10),
        tasks=[
            _task(id="a", tags=["x", "y"]),
            _task(id="b", tags=["y"], repeats=5),
            _task(id="c", tags=[]),
        ],
    )


def test_select_by_tag_keeps_tasks_with_any_of_the_tags() -> None:
    assert [t.id for t in _suite().select(tags=["x"]).tasks] == ["a"]
    assert [t.id for t in _suite().select(tags=["x", "y"]).tasks] == ["a", "b"]


def test_select_by_id_and_combined_filters() -> None:
    assert [t.id for t in _suite().select(task_ids=["c", "a"]).tasks] == ["a", "c"]
    assert [t.id for t in _suite().select(tags=["y"], task_ids=["b", "c"]).tasks] == ["b"]


def test_select_without_filters_keeps_everything() -> None:
    assert len(_suite().select().tasks) == 3


def test_select_rejects_unknown_ids_and_empty_results() -> None:
    with pytest.raises(ValueError, match="unknown task id"):
        _suite().select(task_ids=["nope"])
    with pytest.raises(ValueError, match="no tasks match"):
        _suite().select(tags=["z"])


def test_overrides_beat_task_and_suite_values() -> None:
    suite = _suite().with_overrides(repeats=2, timeout_s=1.5)
    assert [(suite.repeats_for(t), suite.timeout_for(t)) for t in suite.tasks] == [(2, 1.5)] * 3


def test_partial_overrides_leave_other_values_alone() -> None:
    suite = _suite().with_overrides(repeats=2)
    assert [suite.repeats_for(t) for t in suite.tasks] == [2, 2, 2]
    assert suite.timeout_for(suite.tasks[0]) == 10
    assert _suite().with_overrides().repeats_for(_suite().tasks[1]) == 5
