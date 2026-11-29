import pytest

from agent_evals.judges import JudgeError
from agent_evals.judges.anthropic import AnthropicJudge
from agent_evals.judges.factory import build_judge
from agent_evals.judges.mock import MockJudge
from agent_evals.judges.openai import OpenAIJudge


def test_mock_needs_no_model_or_key() -> None:
    assert isinstance(build_judge("mock"), MockJudge)


def test_real_providers_build_with_model_and_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    assert isinstance(build_judge("anthropic", "some-model"), AnthropicJudge)
    assert isinstance(build_judge("openai", "some-model"), OpenAIJudge)


def test_model_can_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    monkeypatch.setenv("AGENT_EVALS_JUDGE_MODEL", "env-model")
    assert isinstance(build_judge("openai"), OpenAIJudge)


def test_missing_model_is_an_error_not_a_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AGENT_EVALS_JUDGE_MODEL", raising=False)
    with pytest.raises(JudgeError, match="no judge model"):
        build_judge("anthropic")


def test_missing_api_key_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(JudgeError, match="ANTHROPIC_API_KEY"):
        build_judge("anthropic", "m")


def test_unknown_provider() -> None:
    with pytest.raises(JudgeError, match="unknown judge provider"):
        build_judge("cohere", "m")
