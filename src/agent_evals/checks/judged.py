"""The LLM-as-judge check."""

from __future__ import annotations

from typing import Any

from pydantic import Field

from agent_evals.checks.base import (
    CheckContext,
    CheckResult,
    StrictParams,
    errored,
    failed,
    passed,
    register,
)
from agent_evals.judges.base import JudgeError


class LlmJudgeParams(StrictParams):
    rubric: str = Field(min_length=1)
    threshold: float = Field(default=0.7, ge=0, le=1)


@register("llm_judge", LlmJudgeParams, scalar_param="rubric")
async def llm_judge(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when the judge's score reaches ``threshold``.

    A judge that cannot answer (no judge configured, API outage, unparseable reply
    twice) yields ``error``, never ``fail``: the agent has not been shown to be wrong.
    """
    if ctx.judge is None:
        return errored("llm_judge needs a judge; configure one with --judge")
    try:
        verdict = await ctx.judge.judge(params.rubric, ctx.task, ctx.result)
    except JudgeError as exc:
        return errored(f"judge failed: {exc}")
    detail = f"score {verdict.score:.2f} (threshold {params.threshold:g}): {verdict.reason}"
    if verdict.score >= params.threshold:
        return passed(detail, score=verdict.score)
    return failed(detail, score=verdict.score)
