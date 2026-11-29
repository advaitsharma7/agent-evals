"""The shipped GitHub Actions files are valid YAML and reference commands that exist."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load(path: str) -> dict:
    return yaml.safe_load((ROOT / path).read_text())


def test_ci_workflow_runs_lint_type_check_and_tests() -> None:
    workflow = load(".github/workflows/ci.yml")
    steps = [step.get("run", "") for job in workflow["jobs"].values() for step in job["steps"]]
    for command in ("ruff check .", "ruff format --check .", "mypy --strict src", "pytest"):
        assert command in steps
    assert set(workflow[True]) == {"push", "pull_request"}
