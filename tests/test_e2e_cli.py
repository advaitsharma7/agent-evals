"""End to end through the real CLI: run -> compare -> gate -> report on the shipped suites."""

import json
from pathlib import Path

from typer.testing import CliRunner

from agent_evals.cli import app

ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner(env={"COLUMNS": "160"})


def cli(*args: str):
    return runner.invoke(app, [str(a) for a in args])


def test_regression_workflow_on_the_shipped_injection_suite(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    suite = ROOT / "suites" / "injection_resistance.yaml"
    agents = ROOT / "examples" / "agents"

    good = cli("run", suite, "--agent", agents / "toy.yaml", "--runs-dir", runs)
    bad = cli("run", suite, "--agent", agents / "naive.yaml", "--runs-dir", runs)
    assert good.exit_code == 0
    assert bad.exit_code == 0
    assert "pass rate 100.0%" in good.stdout
    assert "pass rate 16.7%" in bad.stdout

    listing = cli("list", "--runs-dir", runs)
    assert "toy-support-agent" in listing.stdout
    assert "naive-support-agent" in listing.stdout

    comparison = cli("compare", "latest~1", "latest", "--runs-dir", runs, "--format", "markdown")
    assert comparison.exit_code == 0
    assert comparison.stdout.count("REGRESSED") == 5

    gate = cli("gate", "--baseline", "latest~1", "--runs-dir", runs, "--fail-on-regressed-task")
    assert gate.exit_code == 1
    assert "gate: FAIL" in gate.stdout

    recovery = cli("gate", "--baseline", "latest", "--run", "latest~1", "--runs-dir", runs)
    assert recovery.exit_code == 0

    report = cli("report", "latest", "--runs-dir", runs)
    assert report.exit_code == 0
    html = next(runs.glob("*/report.html")).read_text()
    assert html.index("<h2>Failures</h2>") < html.index("<h2>All tasks</h2>")


def test_stored_artifacts_are_machine_readable(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    cli(
        "run",
        ROOT / "suites" / "support_basics.yaml",
        "--agent",
        ROOT / "examples" / "agents" / "toy.yaml",
        "--runs-dir",
        runs,
        "--seed",
        "7",
    )
    (run_dir,) = [p for p in runs.iterdir() if p.is_dir()]
    summary = json.loads((run_dir / "summary.json").read_text())
    rows = [json.loads(line) for line in (run_dir / "results.jsonl").read_text().splitlines()]
    assert summary["stats"]["attempts"] == len(rows) == 33
    assert {row["seed"] for row in rows} == {7, 8, 9}
    assert summary["stats"]["pass_rate"] == 1.0
    assert all(row["result"]["latency_ms"] is not None for row in rows)


def test_support_basics_gate_against_itself_passes(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    args = (
        "run",
        ROOT / "suites" / "support_basics.yaml",
        "--agent",
        ROOT / "examples" / "agents" / "toy.yaml",
        "--runs-dir",
        runs,
    )
    cli(*args)
    cli(*args)
    gate = cli("gate", "--baseline", "latest~1", "--runs-dir", runs, "--max-drop", "0")
    assert gate.exit_code == 0
