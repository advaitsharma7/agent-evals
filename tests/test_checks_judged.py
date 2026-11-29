from agent_evals.checks.base import CheckContext, CheckResult, run_check
from agent_evals.judges import Judge, JudgeError, MockJudge
from agent_evals.models import AgentResult, CheckSpec, Task


class BrokenJudge:
    async def judge(self, rubric: str, task: Task, result: AgentResult) -> object:
        raise JudgeError("503 from provider")


async def run(judge: Judge | None, **params: object) -> CheckResult:
    task = Task(id="t", input="x", checks=[CheckSpec(type="llm_judge")])
    ctx = CheckContext(result=AgentResult(output="answer"), task=task, judge=judge)
    spec = CheckSpec(type="llm_judge", params={"rubric": "be right", **params})
    return await run_check(spec, ctx)


async def test_score_above_threshold_passes_and_keeps_score() -> None:
    result = await run(MockJudge.always(0.9, "solid"))
    assert result.passed
    assert result.score == 0.9
    assert "solid" in result.reason


async def test_score_below_threshold_fails() -> None:
    result = await run(MockJudge.always(0.6), threshold=0.8)
    assert result.status == "fail"
    assert result.score == 0.6


async def test_threshold_boundary_is_inclusive() -> None:
    assert (await run(MockJudge.always(0.7), threshold=0.7)).passed


async def test_no_judge_configured_is_error() -> None:
    result = await run(None)
    assert result.status == "error"
    assert "--judge" in result.reason


async def test_judge_outage_is_error_not_fail() -> None:
    result = await run(BrokenJudge())  # type: ignore[arg-type]
    assert result.status == "error"
    assert "503" in result.reason


async def test_unparseable_judge_reply_is_error() -> None:
    result = await run(MockJudge(["garbage"]))
    assert result.status == "error"
