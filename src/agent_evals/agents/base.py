"""The agent interface every adapter implements."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from pydantic import ValidationError

from agent_evals.models import AgentInput, AgentResult


@runtime_checkable
class Agent(Protocol):
    """Something that can attempt a task.

    Adapters report failures by returning an :class:`AgentResult` with ``error`` set
    rather than raising, so the runner can retry them.
    """

    async def run(self, task_input: AgentInput) -> AgentResult: ...


def coerce_result(value: Any) -> AgentResult:
    """Turn what a user agent returned into an :class:`AgentResult`.

    Accepts an ``AgentResult``, a plain string (the output) or a mapping with
    ``AgentResult`` fields.
    """
    if isinstance(value, AgentResult):
        return value
    if isinstance(value, str):
        return AgentResult(output=value)
    if isinstance(value, dict):
        try:
            return AgentResult.model_validate(value)
        except ValidationError as exc:
            return AgentResult(error=f"agent returned an invalid result: {exc.errors()[0]['msg']}")
    return AgentResult(error=f"agent returned unsupported type {type(value).__name__}")
