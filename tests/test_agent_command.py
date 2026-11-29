import sys
import textwrap
import time
from pathlib import Path

import pytest

from agent_evals.agents.base import Agent
from agent_evals.agents.command import CommandAgent
from agent_evals.models import AgentInput, Message


def make_input(text: str = "ping") -> AgentInput:
    return AgentInput(task_id="t", messages=[Message(role="user", content=text)], seed=3)


def script(tmp_path: Path, body: str) -> CommandAgent:
    path = tmp_path / "agent.py"
    path.write_text(textwrap.dedent(body))
    return CommandAgent([sys.executable, str(path)], timeout_s=5)


async def test_round_trip_json(tmp_path: Path) -> None:
    agent = script(
        tmp_path,
        """
        import json, sys
        task = json.load(sys.stdin)
        print(json.dumps({
            "output": "got " + task["messages"][-1]["content"] + f" seed={task['seed']}",
            "tool_calls": [{"name": "lookup", "arguments": {"q": 1}}],
            "usage": {"input_tokens": 4, "output_tokens": 2},
        }))
        """,
    )
    result = await agent.run(make_input())
    assert result.output == "got ping seed=3"
    assert result.tool_calls[0].name == "lookup"
    assert result.usage is not None
    assert result.usage.total_tokens == 6
    assert result.error is None


async def test_timeout_kills_the_process(tmp_path: Path) -> None:
    marker = tmp_path / "survived"
    agent = script(
        tmp_path,
        f"""
        import time, pathlib
        time.sleep(30)
        pathlib.Path({str(marker)!r}).write_text("alive")
        """,
    )
    agent._timeout_s = 0.3
    started = time.monotonic()
    result = await agent.run(make_input())
    assert time.monotonic() - started < 5
    assert result.error is not None
    assert "timed out" in result.error
    assert not marker.exists()


async def test_nonzero_exit_reports_stderr(tmp_path: Path) -> None:
    agent = script(tmp_path, "import sys; sys.stderr.write('bad things'); sys.exit(3)")
    result = await agent.run(make_input())
    assert result.error is not None
    assert "status 3" in result.error
    assert "bad things" in result.error


async def test_invalid_json_stdout(tmp_path: Path) -> None:
    result = await script(tmp_path, "print('not json')").run(make_input())
    assert result.error is not None
    assert "not valid JSON" in result.error


async def test_non_object_json_stdout(tmp_path: Path) -> None:
    result = await script(tmp_path, "print('[1, 2]')").run(make_input())
    assert result.error == "command stdout must be a JSON object"


async def test_missing_executable() -> None:
    result = await CommandAgent(["/no/such/binary"]).run(make_input())
    assert result.error is not None
    assert "cannot start" in result.error


def test_string_command_is_split_shell_style() -> None:
    assert CommandAgent('python -c "print(1)"')._argv == ["python", "-c", "print(1)"]


def test_empty_command_rejected() -> None:
    with pytest.raises(ValueError, match="empty"):
        CommandAgent([])


def test_satisfies_agent_protocol() -> None:
    assert isinstance(CommandAgent(["true"]), Agent)
