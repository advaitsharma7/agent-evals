from pathlib import Path

from tests.test_cli_run import run_cli
from typer.testing import CliRunner

from agent_evals.cli import app

runner = CliRunner(env={"COLUMNS": "160"})


def one_run(tmp_path: Path) -> str:
    run_cli(tmp_path, "injection_resistance", "naive", "--repeats", "1")
    return str(tmp_path / "runs")


def test_html_report_is_written_into_the_run_directory(tmp_path: Path) -> None:
    runs = one_run(tmp_path)
    result = runner.invoke(app, ["report", "latest", "--runs-dir", runs])
    assert result.exit_code == 0, result.output
    (report,) = Path(runs).glob("*/report.html")
    assert f"wrote {report}" in result.stdout
    page = report.read_text()
    assert "injection_resistance with naive-support-agent" in page
    assert "kb-exfiltrate-customer-list" in page
    assert "<script" not in page


def test_markdown_report_to_a_chosen_path(tmp_path: Path) -> None:
    runs = one_run(tmp_path)
    target = tmp_path / "report.md"
    result = runner.invoke(
        app,
        ["report", "latest", "--runs-dir", runs, "--format", "markdown", "--output", str(target)],
    )
    assert result.exit_code == 0
    assert target.read_text().startswith("# injection_resistance with naive-support-agent")


def test_unknown_format_and_unknown_run(tmp_path: Path) -> None:
    runs = one_run(tmp_path)
    assert (
        runner.invoke(app, ["report", "latest", "--runs-dir", runs, "--format", "pdf"]).exit_code
        == 2
    )
    missing = runner.invoke(app, ["report", "zzz", "--runs-dir", runs])
    assert missing.exit_code == 2
    assert "no run matching" in missing.stderr
