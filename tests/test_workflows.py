"""The shipped GitHub Actions files are valid YAML and reference commands that exist."""

from pathlib import Path

import yaml
from typer.testing import CliRunner

from agent_evals.cli import app

ROOT = Path(__file__).resolve().parent.parent


def load(path: str) -> dict:
    return yaml.safe_load((ROOT / path).read_text())


def test_ci_workflow_runs_lint_type_check_and_tests() -> None:
    workflow = load(".github/workflows/ci.yml")
    steps = [step.get("run", "") for job in workflow["jobs"].values() for step in job["steps"]]
    for command in ("ruff check .", "ruff format --check .", "mypy --strict src", "pytest"):
        assert command in steps
    assert set(workflow[True]) == {"push", "pull_request"}


def test_example_pr_workflow_uses_only_real_cli_commands_and_flags() -> None:
    workflow = load("examples/ci/agent-evals.yml")
    commands = [
        step["run"]
        for step in workflow["jobs"]["evals"]["steps"]
        if step.get("run", "").startswith("agent-evals")
    ]
    assert len(commands) == 3
    runner = CliRunner(env={"COLUMNS": "200"})
    for command in commands:
        _, name, *rest = command.split()
        help_text = runner.invoke(app, [name, "--help"]).stdout
        for flag in (part for part in rest if part.startswith("--")):
            assert flag in help_text, f"{flag} is not an option of {name}"


def test_example_pr_workflow_writes_the_markdown_comparison_to_the_job_summary() -> None:
    text = (ROOT / "examples/ci/agent-evals.yml").read_text()
    assert '>> "$GITHUB_STEP_SUMMARY"' in text
    assert "--format markdown" in text
