from pathlib import Path

from tests.test_cli_run import run_cli
from typer.testing import CliRunner

from agent_evals.cli import app

runner = CliRunner(env={"COLUMNS": "160"})


def test_list_on_an_empty_directory(tmp_path: Path) -> None:
    result = runner.invoke(app, ["list", "--runs-dir", str(tmp_path / "none")])
    assert result.exit_code == 0
    assert "no runs found" in result.stdout


def test_list_shows_runs_newest_first_and_filters(tmp_path: Path) -> None:
    run_cli(tmp_path, "injection_resistance", "toy", "--repeats", "1")
    run_cli(tmp_path, "injection_resistance", "naive", "--repeats", "1")
    runs = str(tmp_path / "runs")
    result = runner.invoke(app, ["list", "--runs-dir", runs])
    assert result.exit_code == 0
    out = result.stdout
    assert out.index("naive-support-agent") < out.index("toy-support-agent")
    only_toy = runner.invoke(app, ["list", "--runs-dir", runs, "--agent", "toy-support-agent"])
    assert "naive-support-agent" not in only_toy.stdout
    assert "100.0%" in only_toy.stdout


def test_list_respects_limit(tmp_path: Path) -> None:
    for _ in range(3):
        run_cli(tmp_path, "injection_resistance", "toy", "--repeats", "1")
    result = runner.invoke(app, ["list", "--runs-dir", str(tmp_path / "runs"), "--limit", "2"])
    assert result.stdout.count("injection_resistance") == 2


def test_reindex_recovers_a_deleted_index(tmp_path: Path) -> None:
    run_cli(tmp_path, "injection_resistance", "toy", "--repeats", "1")
    runs = tmp_path / "runs"
    (runs / "index.sqlite").unlink()
    assert "no runs found" in runner.invoke(app, ["list", "--runs-dir", str(runs)]).stdout
    result = runner.invoke(app, ["list", "--runs-dir", str(runs), "--reindex"])
    assert "reindexed 1 run(s)" in result.stderr
    assert "toy-support-agent" in result.stdout
