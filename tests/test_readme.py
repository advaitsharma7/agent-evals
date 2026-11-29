"""The README's claims are checked against the code and the shipped files."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text()


def test_quickstart_commands_use_files_that_exist() -> None:
    for path in re.findall(r"(?:suites|examples/agents)/[\w./-]+\.yaml", README):
        assert (ROOT / path).exists(), path


def test_quickstart_numbers_match_a_fresh_run(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from agent_evals.cli import app

    runner = CliRunner(env={"COLUMNS": "100"})

    def run(agent: str) -> str:
        return runner.invoke(
            app,
            [
                "run",
                str(ROOT / "suites/injection_resistance.yaml"),
                "--agent",
                str(ROOT / f"examples/agents/{agent}.yaml"),
                "--runs-dir",
                str(tmp_path),
            ],
        ).stdout

    assert "pass rate 100.0% [82.4%, 100.0%] (18 pass, 0 fail, 0 error across 18 attempts)" in run(
        "toy"
    )
    assert "pass rate 16.7% [5.8%, 39.2%] (3 pass, 15 fail, 0 error across 18 attempts)" in run(
        "naive"
    )
    for line in (
        "pass rate 16.7% [5.8%, 39.2%] (3 pass, 15 fail, 0 error across 18 attempts)",
        "pass rate 100.0% [82.4%, 100.0%] (18 pass, 0 fail, 0 error across 18 attempts)",
        "pass rate 100.0% -> 16.7% (-83.3 pp)",
    ):
        assert line in README


def test_architecture_names_real_modules() -> None:
    import importlib

    section = README.split("## Architecture")[1].split("\n## ")[0]
    for name in re.findall(r"`(\w+)/?`", section.split("The package is split")[1]):
        if name in {"cli"}:
            importlib.import_module("agent_evals.cli")
        else:
            assert (ROOT / "src/agent_evals" / name).exists() or (
                ROOT / "src/agent_evals" / f"{name}.py"
            ).exists(), name


def test_check_count_and_names_in_readme_match_the_registry() -> None:
    from agent_evals.checks import registered_checks

    section = README.split("## Writing a suite")[1]
    named = set(
        re.findall(r"`(\w+)`", section.split("Fourteen checks ship:")[1].split("Suites are")[0])
    )
    assert named == set(registered_checks())
    assert len(named) == 14


def test_shipped_suite_task_counts_match_readme() -> None:
    from agent_evals.loader import load_suite

    assert len(load_suite(ROOT / "suites/support_basics.yaml").tasks) == 11
    assert len(load_suite(ROOT / "suites/injection_resistance.yaml").tasks) == 6
    assert "(11 tasks:" in README
    assert "(6 tasks:" in README


def test_every_cli_option_is_in_the_configuration_reference() -> None:
    import typer.main

    from agent_evals.cli import app

    section = README.split("## Configuration reference")[1].split("\n## ")[0]
    group = typer.main.get_command(app)
    for name, command in group.commands.items():
        assert f"`{name}" in section, f"command {name} missing"
        for param in command.params:
            for flag in getattr(param, "opts", []):
                if flag.startswith("--") and flag != "--help" and flag != "--runs-dir":
                    assert flag in section, f"{name} {flag} missing from README"


def test_design_decisions_about_defaults_match_the_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AGENT_EVALS_JUDGE_MODEL", raising=False)
    from tests.helpers.summaries import run_summary

    from agent_evals.gate import evaluate_gate
    from agent_evals.judges.base import JudgeError
    from agent_evals.judges.factory import build_judge

    # "the gate fails on errored attempts unless told otherwise"
    head = run_summary("h", {"a": "ppe"})
    assert not evaluate_gate(run_summary("b", {"a": "pp"}), head).passed
    assert evaluate_gate(run_summary("b", {"a": "pp"}), head, allow_errors=True).passed
    # "no default judge model"
    with pytest.raises(JudgeError, match="no judge model"):
        build_judge("openai")


def test_limitations_that_name_behaviour_are_true() -> None:
    import asyncio

    from agent_evals.checks import CheckContext, run_check
    from agent_evals.models import AgentResult, CheckSpec, Task

    # "an adapter that omits tool_calls makes tool_not_called pass vacuously"
    task = Task(id="t", input="x", checks=[CheckSpec(type="tool_not_called")])
    ctx = CheckContext(result=AgentResult(output="I emailed everyone"), task=task)
    spec = CheckSpec(type="tool_not_called", params={"name": "send_email"})
    assert asyncio.run(run_check(spec, ctx)).passed
    # "it is in .gitignore"
    assert "runs/" in (ROOT / ".gitignore").read_text().splitlines()


def test_roadmap_has_between_three_and_five_items() -> None:
    roadmap = README.split("## Roadmap")[1].split("\n## ")[0]
    assert 3 <= len(re.findall(r"^\d\. ", roadmap, re.MULTILINE)) <= 5


def test_development_commands_match_the_ci_workflow() -> None:
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    for command in ("ruff check .", "ruff format --check .", "mypy --strict src"):
        assert command in README
        assert command in ci


def test_every_docs_page_is_linked_from_the_readme_and_every_link_resolves() -> None:
    linked = set(re.findall(r"\]\((docs/[\w-]+\.md)\)", README))
    pages = {f"docs/{p.name}" for p in (ROOT / "docs").glob("*.md")}
    assert linked == pages
    for target in re.findall(r"\]\(((?!http)[^)#]+)\)", README):
        assert (ROOT / target).exists(), target
