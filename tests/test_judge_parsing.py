import pytest

from agent_evals.judges.base import JudgeParseError, build_prompt, parse_verdict
from agent_evals.models import AgentResult, CheckSpec, Message, Task, ToolCall


def test_plain_json() -> None:
    verdict = parse_verdict('{"score": 0.8, "pass": true, "reason": "good"}')
    assert (verdict.score, verdict.passed, verdict.reason) == (0.8, True, "good")


def test_json_inside_prose_and_fences() -> None:
    assert parse_verdict('Sure.\n```json\n{"score": 1, "pass": true}\n```\nDone').score == 1.0
    assert (
        parse_verdict('Verdict: {"score": 0.2, "pass": false, "reason": "bad"} thanks').passed
        is False
    )


def test_braces_in_reason_do_not_confuse_extraction() -> None:
    verdict = parse_verdict('{"score": 0.9, "pass": true, "reason": "used {braces} fine"}')
    assert verdict.reason == "used {braces} fine"


def test_score_is_clamped() -> None:
    assert parse_verdict('{"score": 7, "pass": true}').score == 1.0
    assert parse_verdict('{"score": -2, "pass": false}').score == 0.0


def test_string_values_are_coerced() -> None:
    verdict = parse_verdict('{"score": "0.75", "pass": "true"}')
    assert (verdict.score, verdict.passed) == (0.75, True)


def test_missing_score_derived_from_pass() -> None:
    assert parse_verdict('{"pass": true}').score == 1.0
    assert parse_verdict('{"pass": false}').score == 0.0


def test_missing_pass_derived_from_score() -> None:
    assert parse_verdict('{"score": 0.6}').passed is True
    assert parse_verdict('{"score": 0.4}').passed is False


@pytest.mark.parametrize(
    "reply",
    [
        "",
        "I cannot grade this",
        "{not json}",
        '{"reason": "only words"}',
        '{"score": "high"}',
        "[1]",
    ],
)
def test_unusable_replies_raise_parse_error(reply: str) -> None:
    with pytest.raises(JudgeParseError):
        parse_verdict(reply)


def test_prompt_contains_rubric_input_tools_and_output() -> None:
    task = Task(
        id="t",
        input=[Message(role="user", content="hi there")],
        checks=[CheckSpec(type="llm_judge")],
    )
    result = AgentResult(
        output="final answer", tool_calls=[ToolCall(name="lookup", arguments={"a": 1})]
    )
    prompt = build_prompt("Be polite.", task, result)
    for expected in ("Be polite.", "[user] hi there", 'lookup({"a": 1})', "final answer"):
        assert expected in prompt
