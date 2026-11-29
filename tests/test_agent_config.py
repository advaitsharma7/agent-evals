import asyncio
import sys
from pathlib import Path

import pytest

from agent_evals.agents.command import CommandAgent
from agent_evals.agents.config import (
    AgentConfigError,
    HttpAgentConfig,
    build_agent,
    load_agent_config,
    parse_agent_config,
)
from agent_evals.agents.http import HttpAgent
from agent_evals.agents.python import PythonAgent
from agent_evals.models import AgentInput, Message


def test_python_config_builds_python_agent() -> None:
    config = parse_agent_config({"name": "a", "type": "python", "target": "os.path:join"})
    assert isinstance(build_agent(config), PythonAgent)


def test_http_config_has_sensible_defaults() -> None:
    config = parse_agent_config({"name": "a", "type": "http", "url": "https://x.test"})
    assert isinstance(config, HttpAgentConfig)
    assert config.request == {"input": "$input"}
    assert isinstance(build_agent(config), HttpAgent)


def test_command_config_builds_command_agent() -> None:
    config = parse_agent_config({"name": "a", "type": "command", "command": "python agent.py"})
    assert isinstance(build_agent(config), CommandAgent)


def test_unknown_type_is_reported() -> None:
    with pytest.raises(AgentConfigError, match="invalid agent config"):
        parse_agent_config({"name": "a", "type": "carrier-pigeon"}, source="a.yaml")


def test_missing_field_is_reported_by_name() -> None:
    with pytest.raises(AgentConfigError, match="target"):
        parse_agent_config({"name": "a", "type": "python"})


def test_extra_fields_rejected() -> None:
    with pytest.raises(AgentConfigError, match="turbo"):
        parse_agent_config({"name": "a", "type": "python", "target": "x:y", "turbo": True})


def test_load_from_file(tmp_path: Path) -> None:
    path = tmp_path / "agent.yaml"
    path.write_text("name: demo\ntype: python\ntarget: os.path:join\n")
    assert load_agent_config(path).name == "demo"


def test_load_missing_or_bad_yaml(tmp_path: Path) -> None:
    with pytest.raises(AgentConfigError, match="cannot read"):
        load_agent_config(tmp_path / "missing.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: [oops")
    with pytest.raises(AgentConfigError, match="invalid YAML"):
        load_agent_config(bad)


def test_command_runs_from_the_config_files_directory(tmp_path: Path) -> None:
    (tmp_path / "agent.py").write_text(
        'import json, os; print(json.dumps({"output": os.path.basename(os.getcwd())}))\n'
    )
    (tmp_path / "agent.yaml").write_text(
        f"name: here\ntype: command\ncommand: [{sys.executable}, agent.py]\n"
    )
    agent = build_agent(load_agent_config(tmp_path / "agent.yaml"))
    result = asyncio.run(
        agent.run(AgentInput(task_id="t", messages=[Message(role="user", content="x")]))
    )
    assert result.output == tmp_path.name


def test_cwd_option_is_relative_to_the_config_file(tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "agent.yaml").write_text("name: a\ntype: command\ncommand: [echo]\ncwd: sub\n")
    config = load_agent_config(tmp_path / "agent.yaml")
    assert config.resolve("sub") == tmp_path.resolve() / "sub"


def test_base_dir_is_not_serialized_into_the_config_dump(tmp_path: Path) -> None:
    (tmp_path / "agent.yaml").write_text("name: a\ntype: command\ncommand: [echo]\n")
    dump = load_agent_config(tmp_path / "agent.yaml").model_dump()
    assert str(tmp_path) not in str(dump)
