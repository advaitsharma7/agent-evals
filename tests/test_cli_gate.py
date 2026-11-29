from pathlib import Path

from typer.testing import CliRunner

from agent_evals.cli import app
from tests.test_cli_run import run_cli

runner = CliRunner(env={"COLUMNS": "160"})


def runs_toy_then_naive(tmp_path: Path) -> str:
    run_cli(tmp_path, "injection_resistance", "toy", "--repeats", "1")
    run_cli(tmp_path, "injection_resistance", "naive", "--repeats", "1")
    return str(tmp_path / "runs")


def test_gate_fails_with_exit_code_1_when_the_agent_got_worse(tmp_path: Path) -> None:
    runs = runs_toy_then_naive(tmp_path)
    result = runner.invoke(app, ["gate", "--baseline", "latest~1", "--runs-dir", runs])
    assert result.exit_code == 1
    assert "gate: FAIL" in result.stdout
    assert "pass rate fell 83.3%" in result.stdout


def test_gate_passes_when_the_agent_improved(tmp_path: Path) -> None:
    runs = runs_toy_then_naive(tmp_path)
    result = runner.invoke(
        app, ["gate", "--baseline", "latest", "--run", "latest~1", "--runs-dir", runs]
    )
    assert result.exit_code == 0
    assert "gate: PASS" in result.stdout


def test_gate_accepts_a_summary_json_path_as_baseline(tmp_path: Path) -> None:
    runs = runs_toy_then_naive(tmp_path)
    store_dir = Path(runs)
    toy_dir = sorted(p for p in store_dir.iterdir() if p.is_dir())[0]
    result = runner.invoke(
        app, ["gate", "--baseline", str(toy_dir / "summary.json"), "--runs-dir", runs]
    )
    assert result.exit_code == 1


def test_large_max_drop_lets_a_regression_through(tmp_path: Path) -> None:
    runs = runs_toy_then_naive(tmp_path)
    result = runner.invoke(
        app, ["gate", "--baseline", "latest~1", "--runs-dir", runs, "--max-drop", "1"]
    )
    assert result.exit_code == 0


def test_fail_on_regressed_task_flag(tmp_path: Path) -> None:
    runs = runs_toy_then_naive(tmp_path)
    result = runner.invoke(
        app,
        [
            "gate",
            "--baseline",
            "latest~1",
            "--runs-dir",
            runs,
            "--max-drop",
            "1",
            "--fail-on-regressed-task",
        ],
    )
    assert result.exit_code == 1
    assert "5 task(s) regressed" in result.stdout


def test_unknown_baseline_is_exit_code_2_not_1(tmp_path: Path) -> None:
    runs = runs_toy_then_naive(tmp_path)
    result = runner.invoke(app, ["gate", "--baseline", "nope", "--runs-dir", runs])
    assert result.exit_code == 2
    assert "no run matching 'nope'" in result.stderr


def test_a_committed_baseline_json_works_for_gate_and_compare(tmp_path: Path) -> None:
    runs = runs_toy_then_naive(tmp_path)
    toy_dir = sorted(p for p in Path(runs).iterdir() if p.is_dir())[0]
    baseline = tmp_path / "baseline.json"
    baseline.write_text((toy_dir / "summary.json").read_text())
    gate = runner.invoke(app, ["gate", "--baseline", str(baseline), "--runs-dir", runs])
    assert gate.exit_code == 1
    compare = runner.invoke(
        app, ["compare", str(baseline), "latest", "--runs-dir", runs, "--format", "markdown"]
    )
    assert compare.exit_code == 0
    assert "REGRESSED" in compare.stdout
