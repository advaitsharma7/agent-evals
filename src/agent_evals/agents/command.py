"""Adapter that runs an agent as a subprocess speaking JSON over stdin/stdout."""

from __future__ import annotations

import asyncio
import json
import shlex
from collections.abc import Sequence
from pathlib import Path

from agent_evals.agents.base import coerce_result
from agent_evals.models import AgentInput, AgentResult


class CommandAgent:
    """Write the :class:`AgentInput` as JSON to stdin, read a JSON result from stdout.

    The stdout document is an object with ``AgentResult`` fields (``output``,
    ``tool_calls``, ``usage``...). A non-zero exit, unparsable stdout or a timeout is
    reported as ``AgentResult.error``; on timeout the process is killed.
    """

    def __init__(
        self,
        command: str | Sequence[str],
        timeout_s: float = 60.0,
        cwd: str | Path | None = None,
    ) -> None:
        self._argv = shlex.split(command) if isinstance(command, str) else list(command)
        if not self._argv:
            raise ValueError("command must not be empty")
        self._timeout_s = timeout_s
        self._cwd = str(cwd) if cwd is not None else None

    async def run(self, task_input: AgentInput) -> AgentResult:
        payload = task_input.model_dump_json().encode()
        try:
            process = await asyncio.create_subprocess_exec(
                *self._argv,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self._cwd,
            )
        except OSError as exc:
            return AgentResult(error=f"cannot start {self._argv[0]!r}: {exc.strerror}")
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(payload), timeout=self._timeout_s
            )
        except TimeoutError:
            process.kill()
            await process.wait()
            return AgentResult(error=f"command timed out after {self._timeout_s:g}s and was killed")
        if process.returncode != 0:
            tail = stderr.decode(errors="replace").strip()[-300:]
            return AgentResult(error=f"command exited with status {process.returncode}: {tail}")
        try:
            document = json.loads(stdout)
        except json.JSONDecodeError as exc:
            return AgentResult(error=f"command stdout is not valid JSON: {exc.msg}")
        if not isinstance(document, dict):
            return AgentResult(error="command stdout must be a JSON object")
        return coerce_result(document)
