"""Adapter that calls a Python function in-process."""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable
from typing import Any

from agent_evals.agents.base import coerce_result
from agent_evals.importing import import_object
from agent_evals.models import AgentInput, AgentResult


class PythonAgent:
    """Wraps ``fn(task_input) -> AgentResult | str | dict``, sync or async.

    Synchronous functions run in a worker thread so they do not block the event loop:
    concurrency and timeouts keep working. (A timed-out sync function cannot be
    interrupted; its thread runs to completion in the background.)

    Exceptions raised by the function become ``AgentResult.error`` so the runner can
    retry them like any other adapter failure.
    """

    def __init__(self, fn: Callable[[AgentInput], Any]) -> None:
        self._fn = fn

    @classmethod
    def from_path(cls, path: str) -> PythonAgent:
        fn = import_object(path)
        if not callable(fn):
            raise TypeError(f"{path!r} is not callable")
        return cls(fn)

    async def run(self, task_input: AgentInput) -> AgentResult:
        try:
            if inspect.iscoroutinefunction(self._fn):
                value = await self._fn(task_input)
            else:
                value = await asyncio.to_thread(self._fn, task_input)
                if inspect.isawaitable(value):
                    value = await value
        except Exception as exc:
            return AgentResult(error=f"{type(exc).__name__}: {exc}")
        return coerce_result(value)
