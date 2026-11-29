import asyncio
import time

import pytest

from agent_evals.agents.base import Agent
from agent_evals.agents.python import PythonAgent
from agent_evals.models import AgentInput, Message
from agent_evals.runner import invoke


def make_input(text: str = "hello") -> AgentInput:
    return AgentInput(task_id="t", messages=[Message(role="user", content=text)])


async def test_sync_callable() -> None:
    agent = PythonAgent.from_path("tests.helpers.user_agents:echo")
    assert (await agent.run(make_input())).output == "echo: hello"


async def test_async_callable_returning_agent_result() -> None:
    agent = PythonAgent.from_path("tests.helpers.user_agents:async_echo")
    result = await agent.run(make_input("hi"))
    assert result.output == "HI"
    assert result.tool_calls[0].name == "t"


async def test_exception_becomes_error_result() -> None:
    result = await PythonAgent.from_path("tests.helpers.user_agents:crash").run(make_input())
    assert result.error == "ValueError: agent blew up"


def test_non_callable_path_is_rejected() -> None:
    with pytest.raises(TypeError, match="not callable"):
        PythonAgent.from_path("os:sep")


def test_satisfies_agent_protocol() -> None:
    assert isinstance(PythonAgent(lambda i: "x"), Agent)


async def test_sync_functions_do_not_block_the_event_loop() -> None:
    agent = PythonAgent.from_path("tests.helpers.user_agents:slow_sync")
    started = time.monotonic()
    results = await asyncio.gather(*(agent.run(make_input()) for _ in range(5)))
    assert [r.output for r in results] == ["done"] * 5
    assert time.monotonic() - started < 0.8  # sequential execution would take 1.0s


async def test_sync_function_timeout_is_enforced_by_the_runner() -> None:
    agent = PythonAgent.from_path("tests.helpers.user_agents:slow_sync")
    result = await invoke(agent, make_input(), timeout_s=0.05)
    assert result.error == "timed out after 0.05s"
