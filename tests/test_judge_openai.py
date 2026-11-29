import json

import httpx
import pytest
import respx

from agent_evals.judges import JudgeError
from agent_evals.judges.openai import OpenAIJudge
from agent_evals.models import AgentResult, CheckSpec, Task

URL = "https://api.openai.com/v1/chat/completions"


def task() -> Task:
    return Task(id="t", input="q", checks=[CheckSpec(type="llm_judge")])


def reply(text: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def test_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(JudgeError, match="OPENAI_API_KEY"):
        OpenAIJudge(model="m")


@respx.mock
async def test_sends_bearer_token_and_parses_verdict(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    route = respx.post(URL).mock(
        return_value=reply('{"score": 0.4, "pass": false, "reason": "no"}')
    )
    verdict = await OpenAIJudge(model="my-model").judge("r", task(), AgentResult(output="x"))
    assert not verdict.passed
    request = route.calls.last.request
    assert request.headers["authorization"] == "Bearer sk-test"
    body = json.loads(request.read())
    assert body["model"] == "my-model"
    assert body["messages"][0]["role"] == "system"


@respx.mock
async def test_custom_base_url() -> None:
    route = respx.post("http://localhost:8000/v1/chat/completions").mock(
        return_value=reply('{"score": 1, "pass": true}')
    )
    judge = OpenAIJudge(model="m", api_key="k", base_url="http://localhost:8000/")
    assert (await judge.judge("r", task(), AgentResult())).passed
    assert route.called


@respx.mock
async def test_http_error_becomes_judge_error() -> None:
    respx.post(URL).mock(return_value=httpx.Response(401, text="bad key"))
    with pytest.raises(JudgeError, match="401"):
        await OpenAIJudge(model="m", api_key="k").judge("r", task(), AgentResult())


@respx.mock
async def test_unexpected_response_shape_becomes_judge_error() -> None:
    respx.post(URL).mock(return_value=httpx.Response(200, json={"oops": 1}))
    with pytest.raises(JudgeError, match="request failed"):
        await OpenAIJudge(model="m", api_key="k").judge("r", task(), AgentResult())
