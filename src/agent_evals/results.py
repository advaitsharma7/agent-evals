"""Per-attempt records produced by the runner."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from agent_evals.checks.base import CheckResult
from agent_evals.models import AgentResult

AttemptStatus = Literal["pass", "fail", "error"]


class AttemptRecord(BaseModel):
    """One scored attempt of one task."""

    task_id: str
    repeat: int
    tags: list[str] = Field(default_factory=list)
    status: AttemptStatus
    checks: list[CheckResult] = Field(default_factory=list)
    result: AgentResult
    tries: int = 1
    """How many times the agent was invoked (1 + retries after adapter errors)."""
    seed: int | None = None

    @property
    def passed(self) -> bool:
        return self.status == "pass"


def derive_status(result: AgentResult, checks: list[CheckResult]) -> AttemptStatus:
    """Combine an agent result and its check results into one attempt status.

    An adapter error means the agent never produced an answer: ``error``. Otherwise a
    failing check makes the attempt ``fail`` even if another check could not be
    evaluated; only when nothing failed does an unevaluable check make it ``error``.
    """
    if result.error is not None:
        return "error"
    if any(c.status == "fail" for c in checks):
        return "fail"
    if any(c.status == "error" for c in checks):
        return "error"
    return "pass"
