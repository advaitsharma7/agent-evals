"""User-defined checks backed by a Python function."""

from __future__ import annotations

import inspect
from typing import Any

from agent_evals.checks.base import (
    CheckContext,
    CheckResult,
    StrictParams,
    errored,
    failed,
    passed,
    register,
)
from agent_evals.importing import import_object


class PythonParams(StrictParams):
    path: str
    args: dict[str, Any] = {}


def _coerce(outcome: Any) -> CheckResult:
    """Accept ``bool``, ``(bool, reason)``, ``float`` score or a ``CheckResult``."""
    if isinstance(outcome, CheckResult):
        return outcome
    if isinstance(outcome, tuple) and len(outcome) == 2:
        ok, reason = outcome
        return passed(str(reason)) if ok else failed(str(reason))
    if isinstance(outcome, bool):
        return (
            passed("user check returned True") if outcome else failed("user check returned False")
        )
    return errored(f"user check returned {type(outcome).__name__}; expected bool or (bool, reason)")


@register("python", PythonParams, scalar_param="path")
async def python_check(ctx: CheckContext, params: Any) -> CheckResult:
    """Call ``fn(result, task, **args)``; it may be sync or async."""
    fn = import_object(params.path)
    outcome = fn(ctx.result, ctx.task, **params.args)
    if inspect.isawaitable(outcome):
        outcome = await outcome
    return _coerce(outcome)
