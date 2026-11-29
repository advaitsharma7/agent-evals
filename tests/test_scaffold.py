import subprocess
import sys
from pathlib import Path

import pytest

from agent_evals.agents.config import load_agent_config
from agent_evals.loader import load_suite
from agent_evals.scaffold import FILES, write_scaffold


def test_writes_all_files(tmp_path: Path) -> None:
    written = write_scaffold(tmp_path / "evals")
    assert sorted(p.name for p in written) == sorted(FILES)
    assert all(p.exists() for p in written)


def test_scaffolded_suite_and_agent_config_are_valid(tmp_path: Path) -> None:
    write_scaffold(tmp_path)
    suite = load_suite(tmp_path / "suite.yaml")
    assert [t.id for t in suite.tasks] == ["greets-politely", "answers-in-json"]
    assert load_agent_config(tmp_path / "agent.yaml").name == "my-agent"


def test_refuses_to_overwrite_without_force(tmp_path: Path) -> None:
    write_scaffold(tmp_path)
    (tmp_path / "suite.yaml").write_text("mine")
    with pytest.raises(FileExistsError, match="suite.yaml"):
        write_scaffold(tmp_path)
    write_scaffold(tmp_path, overwrite=True)
    assert "my_suite" in (tmp_path / "suite.yaml").read_text()


def test_scaffolded_agent_script_speaks_the_command_protocol(tmp_path: Path) -> None:
    write_scaffold(tmp_path)
    payload = '{"task_id": "t", "messages": [{"role": "user", "content": "hi"}]}'
    completed = subprocess.run(
        [sys.executable, str(tmp_path / "agent.py")],
        input=payload,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Hello! You asked: hi" in completed.stdout
