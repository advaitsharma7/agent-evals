import pytest

from agent_evals.judges import JudgeParseError, LLMJudge, MockJudge
from agent_evals.models import AgentResult, CheckSpec, Task


def task() -> Task:
    return Task(id="t", input="q", checks=[CheckSpec(type="llm_judge")])


async def test_valid_reply_needs_one_call() -> None:
    judge = MockJudge.always(0.9)
    verdict = await judge.judge("rubric", task(), AgentResult(output="a"))
    assert verdict.score == 0.9
    assert judge.calls == 1


async def test_malformed_reply_is_retried_once_with_a_reminder() -> None:
    judge = MockJudge(["I think it is fine", '{"score": 1, "pass": true}'])
    verdict = await judge.judge("rubric", task(), AgentResult(output="a"))
    assert verdict.passed
    assert judge.calls == 2
    assert "could not be parsed" in judge.prompts[1]
    assert "could not be parsed" not in judge.prompts[0]


async def test_two_malformed_replies_raise() -> None:
    judge = MockJudge(["nope"])
    with pytest.raises(JudgeParseError):
        await judge.judge("rubric", task(), AgentResult(output="a"))
    assert judge.calls == 2


async def test_function_replies_see_the_prompt() -> None:
    judge = MockJudge(lambda p: '{"score": 1, "pass": true}' if "magic" in p else '{"score": 0}')
    assert (await judge.judge("r", task(), AgentResult(output="magic"))).passed
    assert not (await judge.judge("r", task(), AgentResult(output="plain"))).passed


async def test_base_class_requires_complete() -> None:
    with pytest.raises(NotImplementedError):
        await LLMJudge().judge("r", task(), AgentResult())
