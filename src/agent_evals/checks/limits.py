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
