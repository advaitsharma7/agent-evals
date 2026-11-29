"""Check results, the evaluation context and the pluggable check registry."""

from __future__ import annotations

import difflib
import inspect
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from agent_evals.models import AgentResult, CheckSpec, Task

if TYPE_CHECKING:
    from agent_evals.judges.base import Judge

Status = Literal["pass", "fail", "error"]


class CheckResult(BaseModel):
    """Outcome of one check on one attempt.

    ``error`` means the check could not be evaluated (misconfiguration, a judge
    outage, a user function that raised). It is reported separately from ``fail``.
    """

    check: str = ""
    status: Status
    reason: str = ""
    score: float | None = None

    @property
    def passed(self) -> bool:
        return self.status == "pass"


def passed(reason: str = "", score: float | None = None) -> CheckResult:
    return CheckResult(status="pass", reason=reason, score=score)


def failed(reason: str, score: float | None = None) -> CheckResult:
    return CheckResult(status="fail", reason=reason, score=score)


def errored(reason: str) -> CheckResult:
    return CheckResult(status="error", reason=reason)


@dataclass(frozen=True)
class CheckContext:
    """What a check can look at when it runs."""

    result: AgentResult
    task: Task
    judge: Judge | None = None


class StrictParams(BaseModel):
    """Base class for check parameter models: unknown keys are errors."""

    model_config = ConfigDict(extra="forbid")


CheckFn = Callable[[CheckContext, Any], CheckResult | Awaitable[CheckResult]]


@dataclass(frozen=True)
class CheckDef:
    name: str
    params_model: type[BaseModel]
    fn: CheckFn
    scalar_param: str = "value"


class CheckConfigError(ValueError):
    """A check in a suite is unknown or has invalid parameters."""


_REGISTRY: dict[str, CheckDef] = {}


def register(
    name: str, params_model: type[BaseModel], scalar_param: str = "value"
) -> Callable[[CheckFn], CheckFn]:
    """Register ``fn`` as the implementation of check type ``name``.

    ``scalar_param`` names the parameter that a bare scalar in a suite file maps to,
    so ``- regex: "^ok"`` means ``pattern: "^ok"``.
    """

    def decorator(fn: CheckFn) -> CheckFn:
        if name in _REGISTRY:
            raise ValueError(f"check {name!r} is already registered")
        _REGISTRY[name] = CheckDef(name, params_model, fn, scalar_param)
        return fn

    return decorator


def registered_checks() -> list[str]:
    return sorted(_REGISTRY)


def scalar_param_for(name: str) -> str:
    """Parameter a bare scalar maps to for check ``name`` (``value`` if unknown)."""
    definition = _REGISTRY.get(name)
    return definition.scalar_param if definition else "value"


def get_check(name: str) -> CheckDef:
    try:
        return _REGISTRY[name]
    except KeyError:
        hint = difflib.get_close_matches(name, _REGISTRY, n=1)
        suggestion = f" Did you mean {hint[0]!r}?" if hint else ""
        known = ", ".join(registered_checks())
        raise CheckConfigError(f"unknown check type {name!r}.{suggestion} Known: {known}") from None


def validate_spec(spec: CheckSpec) -> BaseModel:
    """Validate a spec's parameters against its check's parameter model."""
    definition = get_check(spec.type)
    try:
        return definition.params_model.model_validate(spec.params)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'value'}: {e['msg']}" for e in exc.errors()
        )
        raise CheckConfigError(f"check {spec.type!r}: {details}") from exc


async def run_check(spec: CheckSpec, ctx: CheckContext) -> CheckResult:
    """Evaluate one check. Never raises: any failure to evaluate becomes ``error``."""
    try:
        params = validate_spec(spec)
        outcome = get_check(spec.type).fn(ctx, params)
        if inspect.isawaitable(outcome):
            outcome = await outcome
    except Exception as exc:
        return errored(f"{type(exc).__name__}: {exc}").model_copy(update={"check": spec.type})
    return outcome.model_copy(update={"check": spec.type})
