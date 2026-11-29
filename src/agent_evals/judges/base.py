"""Judge protocol, prompt construction and defensive parsing of judge replies."""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

from pydantic import BaseModel

from agent_evals.models import AgentResult, Task


class JudgeError(Exception):
    """The judge could not produce a usable verdict (outage, auth, unparseable reply)."""


class JudgeParseError(JudgeError):
    """The judge replied, but not with a verdict we could read."""


class JudgeVerdict(BaseModel):
    score: float
    passed: bool
    reason: str = ""


class Judge(Protocol):
    async def judge(self, rubric: str, task: Task, result: AgentResult) -> JudgeVerdict:
        """Grade ``result`` against ``rubric``. Raises :class:`JudgeError` on failure."""
        ...


SYSTEM_PROMPT = (
    "You are a strict grader of AI agent outputs. Grade the agent's final answer against "
    "the rubric. Reply with ONLY a JSON object: "
    '{"score": <number between 0 and 1>, "pass": <true or false>, "reason": "<one sentence>"}.'
)


def _format_input(task: Task) -> str:
    return "\n".join(f"[{m.role}] {m.content}" for m in task.messages())


def build_prompt(rubric: str, task: Task, result: AgentResult) -> str:
    """The user-turn prompt shown to an LLM judge."""
    calls = (
        "\n".join(
            f"- {c.name}({json.dumps(c.arguments, sort_keys=True)})" for c in result.tool_calls
        )
        or "(none)"
    )
    return (
        f"## Rubric\n{rubric.strip()}\n\n"
        f"## Task input\n{_format_input(task)}\n\n"
        f"## Tools the agent called\n{calls}\n\n"
        f"## Agent output\n{result.output}\n"
    )


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def _first_json_object(text: str) -> dict[str, Any] | None:
    decoder = json.JSONDecoder()
    candidates = [text, *(m.group(1) for m in _FENCE.finditer(text))]
    for candidate in candidates:
        for start in (i for i, ch in enumerate(candidate) if ch == "{"):
            try:
                value, _ = decoder.raw_decode(candidate[start:])
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                return value
    return None


def _as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in {"true", "false", "yes", "no"}:
        return value.strip().lower() in {"true", "yes"}
    return None


def _as_score(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return min(1.0, max(0.0, number))


def parse_verdict(text: str) -> JudgeVerdict:
    """Extract a verdict from a model reply, tolerating prose, code fences and loose types."""
    data = _first_json_object(text)
    if data is None:
        raise JudgeParseError(f"no JSON object in judge reply: {text[:120]!r}")
    score = _as_score(data.get("score"))
    verdict = _as_bool(data.get("pass", data.get("passed")))
    if score is None and verdict is None:
        raise JudgeParseError(f"judge reply has neither a usable score nor pass: {data!r:.120}")
    if score is None:
        score = 1.0 if verdict else 0.0
    if verdict is None:
        verdict = score >= 0.5
    return JudgeVerdict(score=score, passed=verdict, reason=str(data.get("reason", "")))


RETRY_NOTICE = (
    "\n\nYour previous reply could not be parsed. Reply with ONLY the JSON object, no other text."
)


class LLMJudge:
    """Shared judge logic: build the prompt, call the model, parse, retry once.

    Subclasses implement :meth:`complete` for one provider.
    """

    async def complete(self, system: str, prompt: str) -> str:
        raise NotImplementedError

    async def judge(self, rubric: str, task: Task, result: AgentResult) -> JudgeVerdict:
        prompt = build_prompt(rubric, task, result)
        try:
            return parse_verdict(await self.complete(SYSTEM_PROMPT, prompt))
        except JudgeParseError:
            return parse_verdict(await self.complete(SYSTEM_PROMPT, prompt + RETRY_NOTICE))
