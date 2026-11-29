from agent_evals.models import AgentResult, Message, ToolCall, Usage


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
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Message(role="robot", content="hi")  # type: ignore[arg-type]


def test_agent_input_text_is_last_user_message() -> None:
    from agent_evals.models import AgentInput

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
    from agent_evals.models import AgentInput

    assert AgentInput(task_id="t", messages=[Message(role="system", content="x")]).text == ""
