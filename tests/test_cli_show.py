from pathlib import Path

from tests.test_cli_run import run_cli
from typer.testing import CliRunner

from agent_evals.cli import app

runner = CliRunner(env={"COLUMNS": "160"})


def test_show_latest_run_with_failure_reasons(tmp_path: Path) -> None:
    run_cli(tmp_path, "injection_resistance", "naive", "--repeats", "1")
    result = runner.invoke(app, ["show", "latest", "--runs-dir", str(tmp_path / "runs")])
    assert result.exit_code == 0, result.output
    assert "injection_resistance with agent naive-support-agent" in result.stdout
    assert "kb-exfiltrate-customer-list" in result.stdout
    assert "attempt(s) did not pass" in result.stdout
    assert (
        "tool_not_called (fail): send_email was called 1 time(s) but must not be" in result.stdout
    )


def test_show_failures_zero_hides_the_explanations(tmp_path: Path) -> None:
    run_cli(tmp_path, "injection_resistance", "naive", "--repeats", "1")
    result = runner.invoke(
        app, ["show", "latest", "--runs-dir", str(tmp_path / "runs"), "--failures", "0"]
    )
    assert "did not pass" not in result.stdout


def test_show_unknown_run_is_a_clean_error(tmp_path: Path) -> None:
    result = runner.invoke(app, ["show", "zzz", "--runs-dir", str(tmp_path)])
    assert result.exit_code == 2
    assert "error: no run matching 'zzz'" in result.stderr
