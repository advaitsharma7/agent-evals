"""A scripted judge for tests and offline demos."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from agent_evals.judges.base import LLMJudge


class MockJudge(LLMJudge):
    """Returns canned raw replies, so parsing and retry paths run for real.

    ``replies`` is either a sequence consumed in order (the last one repeats) or a
    function of the prompt. Every prompt received is kept in ``prompts``.
    """

    def __init__(self, replies: Sequence[str] | Callable[[str], str]) -> None:
        self._replies = replies
        self._calls = 0
        self.prompts: list[str] = []

    @property
    def calls(self) -> int:
        return self._calls

    async def complete(self, system: str, prompt: str) -> str:
        self.prompts.append(prompt)
        self._calls += 1
        if callable(self._replies):
            return self._replies(prompt)
        return self._replies[min(self._calls, len(self._replies)) - 1]

    @classmethod
    def always(cls, score: float, reason: str = "mock verdict") -> MockJudge:
        passed = "true" if score >= 0.5 else "false"
        return cls([f'{{"score": {score}, "pass": {passed}, "reason": "{reason}"}}'])
