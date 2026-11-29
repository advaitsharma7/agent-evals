from agent_evals.agents.base import coerce_result
from agent_evals.models import AgentResult


def test_string_becomes_output() -> None:
    assert coerce_result("hi") == AgentResult(output="hi")


def test_agent_result_passes_through() -> None:
    result = AgentResult(output="x")
    assert coerce_result(result) is result


def test_mapping_is_validated() -> None:
    result = coerce_result({"output": "x", "tool_calls": [{"name": "a", "arguments": {"k": 1}}]})
    assert result.tool_calls[0].arguments == {"k": 1}


def test_invalid_mapping_becomes_error_result() -> None:
    result = coerce_result({"tool_calls": "not a list"})
    assert result.error is not None
    assert "invalid result" in result.error


def test_unsupported_type_becomes_error_result() -> None:
    assert "int" in (coerce_result(5).error or "")
