"""Checks on which tools the agent called."""

from __future__ import annotations

from typing import Any

from pydantic import Field

from agent_evals.checks.base import (
    CheckContext,
    CheckResult,
    StrictParams,
    failed,
    passed,
    register,
)


def is_subset(expected: Any, actual: Any) -> bool:
    """True when ``expected`` is contained in ``actual``.

    Mappings match when every expected key matches; lists must match element by
    element (same length); everything else compares with ``==``.
    """
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            key in actual and is_subset(value, actual[key]) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(expected) == len(actual)
            and all(is_subset(e, a) for e, a in zip(expected, actual, strict=True))
        )
    return bool(expected == actual)


class ToolCalledParams(StrictParams):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    min_times: int = Field(default=1, ge=1)


@register("tool_called", ToolCalledParams)
def tool_called(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when the tool was called (with matching arguments) at least ``min_times``."""
    named = [call for call in ctx.result.tool_calls if call.name == params.name]
    matching = [call for call in named if is_subset(params.arguments, call.arguments)]
    if len(matching) >= params.min_times:
        return passed(f"{params.name} called {len(matching)} time(s)")
    if not named:
        seen = ", ".join(call.name for call in ctx.result.tool_calls) or "no tools"
        return failed(f"{params.name} was not called (saw: {seen})")
    return failed(
        f"{params.name} was called {len(named)} time(s) but {len(matching)} matched "
        f"arguments {params.arguments}; need {params.min_times}"
    )
