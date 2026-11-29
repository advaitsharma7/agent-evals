"""Checks on latency, token use and cost."""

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


class MaxLatencyParams(StrictParams):
    value: float = Field(gt=0)


@register("max_latency_ms", MaxLatencyParams)
def max_latency_ms(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when the attempt took at most ``value`` milliseconds."""
    latency = ctx.result.latency_ms
    if latency is None:
        return errored("no latency was recorded for this attempt")
    if latency <= params.value:
        return passed(f"{latency:.0f} ms (limit {params.value:g} ms)")
    return failed(f"{latency:.0f} ms exceeds limit of {params.value:g} ms")


class MaxTokensParams(StrictParams):
    value: int = Field(ge=0)


@register("max_tokens", MaxTokensParams)
def max_tokens(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when input plus output tokens stay within ``value``."""
    total = ctx.result.usage.total_tokens if ctx.result.usage else None
    if total is None:
        return errored("the agent adapter did not report token usage")
    if total <= params.value:
        return passed(f"{total} tokens (limit {params.value})")
    return failed(f"{total} tokens exceeds limit of {params.value}")


class MaxCostParams(StrictParams):
    value: float = Field(ge=0)


@register("max_cost_usd", MaxCostParams)
def max_cost_usd(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when the reported cost stays within ``value`` US dollars."""
    cost = ctx.result.usage.cost_usd if ctx.result.usage else None
    if cost is None:
        return errored("the agent adapter did not report cost")
    if cost <= params.value:
        return passed(f"${cost:.4f} (limit ${params.value:.4f})")
    return failed(f"${cost:.4f} exceeds limit of ${params.value:.4f}")
