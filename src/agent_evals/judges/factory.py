"""Build a judge from command-line style settings."""

from __future__ import annotations

import os

from agent_evals.judges.anthropic import AnthropicJudge
from agent_evals.judges.base import Judge, JudgeError
from agent_evals.judges.mock import MockJudge
from agent_evals.judges.openai import OpenAIJudge

PROVIDERS = ("anthropic", "openai", "mock")
MODEL_ENV = "AGENT_EVALS_JUDGE_MODEL"


def build_judge(provider: str, model: str | None = None) -> Judge:
    """Create the judge for ``provider``.

    Real providers need a model name, from ``model`` or ``$AGENT_EVALS_JUDGE_MODEL``;
    there is deliberately no default, because model names change and a silently chosen
    one would make runs irreproducible. ``mock`` always passes and exists to exercise
    the wiring offline.
    """
    if provider == "mock":
        return MockJudge.always(1.0, "mock judge always passes")
    if provider not in PROVIDERS:
        raise JudgeError(f"unknown judge provider {provider!r}; choose from {', '.join(PROVIDERS)}")
    chosen = model or os.environ.get(MODEL_ENV)
    if not chosen:
        raise JudgeError(f"no judge model: pass --judge-model or set {MODEL_ENV}")
    if provider == "anthropic":
        return AnthropicJudge(model=chosen)
    return OpenAIJudge(model=chosen)
