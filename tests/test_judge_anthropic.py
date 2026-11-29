import json

import httpx
import pytest
import respx

from agent_evals.judges import JudgeError
from agent_evals.judges.anthropic import AnthropicJudge
from agent_evals.models import AgentResult, CheckSpec, Task

URL = "https://api.anthropic.com/v1/messages"


def task() -> Task:
    return Task(id="t", input="q", checks=[CheckSpec(type="llm_judge")])


def reply(text: str) -> httpx.Response:
    return httpx.Response(200, json={"content": [{"type": "text", "text": text}]})


def test_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(JudgeError, match="ANTHROPIC_API_KEY"):
        AnthropicJudge(model="m")


@respx.mock
async def test_sends_model_key_and_prompt_and_parses_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k-test")
    route = respx.post(URL).mock(return_value=reply('{"score": 0.9, "pass": true, "reason": "ok"}'))
    judge = AnthropicJudge(model="my-model")
    verdict = await judge.judge("be right", task(), AgentResult(output="42"))
    assert verdict.passed
    request = route.calls.last.request
    assert request.headers["x-api-key"] == "k-test"
    assert request.headers["anthropic-version"] == "2023-06-01"
    body = json.loads(request.read())
    assert body["model"] == "my-model"
    assert "be right" in body["messages"][0]["content"]
    assert "42" in body["messages"][0]["content"]


@respx.mock
async def test_malformed_then_valid_reply_retries() -> None:
    route = respx.post(URL).mock(side_effect=[reply("hmm"), reply('{"score": 1, "pass": true}')])
    verdict = await AnthropicJudge(model="m", api_key="k").judge("r", task(), AgentResult())
    assert verdict.passed
    assert route.call_count == 2


@respx.mock
async def test_http_error_becomes_judge_error() -> None:
    respx.post(URL).mock(return_value=httpx.Response(429, text="rate limited"))
    with pytest.raises(JudgeError, match="429"):
        await AnthropicJudge(model="m", api_key="k").judge("r", task(), AgentResult())


@respx.mock
async def test_network_error_becomes_judge_error() -> None:
    respx.post(URL).mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(JudgeError, match="request failed"):
        await AnthropicJudge(model="m", api_key="k").judge("r", task(), AgentResult())
