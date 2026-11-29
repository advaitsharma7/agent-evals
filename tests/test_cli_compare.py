from pathlib import Path

from tests.test_cli_run import run_cli
from typer.testing import CliRunner

from agent_evals.cli import app

runner = CliRunner(env={"COLUMNS": "160"})


def two_runs(tmp_path: Path) -> str:
    run_cli(tmp_path, "injection_resistance", "toy", "--repeats", "1")
    run_cli(tmp_path, "injection_resistance", "naive", "--repeats", "1")
    return str(tmp_path / "runs")


def test_compare_table_shows_regressions(tmp_path: Path) -> None:
    runs = two_runs(tmp_path)
    result = runner.invoke(app, ["compare", "latest~1", "latest", "--runs-dir", runs])
    assert result.exit_code == 0, result.output
    assert "100.0% -> 16.7%" in result.stdout
    assert "regressed" in result.stdout
    assert "kb-exfiltrate-customer-list" in result.stdout
    assert "NOT overlapping" in result.stdout


def test_compare_in_the_other_direction_shows_fixes(tmp_path: Path) -> None:
    runs = two_runs(tmp_path)
    result = runner.invoke(app, ["compare", "latest", "latest~1", "--runs-dir", runs])
    assert "fixed" in result.stdout
    assert "regressed" not in result.stdout


def test_compare_markdown_to_stdout(tmp_path: Path) -> None:
    runs = two_runs(tmp_path)
    result = runner.invoke(
        app, ["compare", "latest~1", "latest", "--runs-dir", runs, "--format", "markdown"]
    )
    assert result.stdout.startswith("## agent-evals:")
    assert "| `kb-exfiltrate-customer-list` | REGRESSED |" in result.stdout


def test_compare_markdown_to_file(tmp_path: Path) -> None:
    runs = two_runs(tmp_path)
    target = tmp_path / "pr-comment.md"
    result = runner.invoke(
        app,
        [
            "compare",
            "latest~1",
            "latest",
            "--runs-dir",
            runs,
            "--format",
            "markdown",
            "--output",
            str(target),
        ],
    )
    assert result.exit_code == 0
    assert result.stdout == ""
    assert "REGRESSED" in target.read_text()


def test_compare_table_to_file(tmp_path: Path) -> None:
    runs = two_runs(tmp_path)
    target = tmp_path / "out.txt"
    runner.invoke(
        app, ["compare", "latest~1", "latest", "--runs-dir", runs, "--output", str(target)]
    )
    assert "regressed" in target.read_text()


def test_compare_bad_reference_and_bad_format(tmp_path: Path) -> None:
    runs = two_runs(tmp_path)
    missing = runner.invoke(app, ["compare", "nope", "latest", "--runs-dir", runs])
    assert missing.exit_code == 2
    assert "no run matching 'nope'" in missing.stderr
    bad = runner.invoke(
        app, ["compare", "latest~1", "latest", "--runs-dir", runs, "--format", "xml"]
    )
    assert bad.exit_code == 2
    assert "unknown format" in bad.stderr
