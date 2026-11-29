import httpx
import pytest
import respx

from agent_evals.agents.base import Agent
from agent_evals.agents.http import (
    HttpAgent,
    expand_env,
    map_response,
    render_template,
)
from agent_evals.models import AgentInput, Message

URL = "https://agent.test/chat"


def make_input(text: str = "where is A1?") -> AgentInput:
    return AgentInput(
        task_id="t1",
        messages=[Message(role="user", content=text)],
        context={"k": "v"},
        seed=7,
    )


def test_render_template_replaces_whole_string_placeholders_keeping_types() -> None:
    values = {"input": "hi", "seed": 7, "messages": [{"role": "user"}]}
    template = {"q": "$input", "opts": {"seed": "$seed"}, "m": "$messages", "lit": "keep $input"}
    assert render_template(template, values) == {
        "q": "hi",
        "opts": {"seed": 7},
        "m": [{"role": "user"}],
        "lit": "keep $input",
    }


def test_render_template_leaves_unknown_placeholders() -> None:
    assert render_template("$nothing", {"input": "x"}) == "$nothing"


def test_expand_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MY_TOKEN", "abc")
    assert expand_env("Bearer ${MY_TOKEN}") == "Bearer abc"
    with pytest.raises(KeyError, match="NOT_SET_VAR"):
        expand_env("${NOT_SET_VAR}")


def test_map_response_full_mapping() -> None:
    body = {
        "reply": {"text": "done"},
        "calls": [{"name": "lookup", "arguments": {"id": 1}}, {"junk": True}],
        "usage": {"in": 10, "out": 5, "usd": 0.002},
    }
    result = map_response(
        body,
        {
            "output": "reply.text",
            "tool_calls": "calls",
            "input_tokens": "usage.in",
            "output_tokens": "usage.out",
            "cost_usd": "usage.usd",
        },
    )
    assert result.output == "done"
    assert [c.name for c in result.tool_calls] == ["lookup"]
    assert result.usage is not None
    assert result.usage.total_tokens == 15
    assert result.usage.cost_usd == 0.002


def test_map_response_without_usage_keys_has_no_usage() -> None:
    assert map_response({"o": "x"}, {"output": "o"}).usage is None


@respx.mock
async def test_posts_rendered_body_and_maps_response() -> None:
    route = respx.post(URL).mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "shipped"}}]})
    )
    agent = HttpAgent(
        URL,
        request={"prompt": "$input", "seed": "$seed", "fixed": 1},
        response={"output": "choices.0.message.content"},
    )
    result = await agent.run(make_input())
    assert result.output == "shipped"
    assert result.error is None
    sent = route.calls.last.request
    assert sent.read() == b'{"prompt":"where is A1?","seed":7,"fixed":1}'


@respx.mock
async def test_headers_expand_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENT_TOKEN", "s3cret")
    route = respx.post(URL).mock(return_value=httpx.Response(200, json={"o": "x"}))
    agent = HttpAgent(URL, {}, {"output": "o"}, headers={"Authorization": "Bearer ${AGENT_TOKEN}"})
    await agent.run(make_input())
    assert route.calls.last.request.headers["authorization"] == "Bearer s3cret"


@respx.mock
async def test_http_error_status_becomes_error_result() -> None:
    respx.post(URL).mock(return_value=httpx.Response(503, text="overloaded"))
    result = await HttpAgent(URL, {}, {"output": "o"}).run(make_input())
    assert result.error is not None
    assert "HTTP 503" in result.error
    assert "overloaded" in result.error


@respx.mock
async def test_connection_error_becomes_error_result() -> None:
    respx.post(URL).mock(side_effect=httpx.ConnectError("refused"))
    result = await HttpAgent(URL, {}, {"output": "o"}).run(make_input())
    assert result.error is not None
    assert "ConnectError" in result.error


@respx.mock
async def test_non_json_body_becomes_error_result() -> None:
    respx.post(URL).mock(return_value=httpx.Response(200, text="<html>"))
    result = await HttpAgent(URL, {}, {"output": "o"}).run(make_input())
    assert result.error is not None


async def test_missing_env_var_is_an_error_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UNSET_TOKEN_X", raising=False)
    agent = HttpAgent(URL, {}, {}, headers={"Authorization": "${UNSET_TOKEN_X}"})
    result = await agent.run(make_input())
    assert result.error is not None
    assert "UNSET_TOKEN_X" in result.error


def test_satisfies_agent_protocol() -> None:
    assert isinstance(HttpAgent(URL, {}, {}), Agent)
