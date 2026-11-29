from pathlib import Path

from typer.testing import CliRunner

from agent_evals.cli import app

runner = CliRunner(env={"COLUMNS": "200"})


def test_init_then_run_the_scaffold_end_to_end(tmp_path: Path) -> None:
    target = tmp_path / "evals"
    created = runner.invoke(app, ["init", str(target)])
    assert created.exit_code == 0, created.output
    assert f"created {target / 'suite.yaml'}" in created.stdout
    assert "next: agent-evals run" in created.stdout

    ran = runner.invoke(
        app,
        [
            "run",
            str(target / "suite.yaml"),
            "--agent",
            str(target / "agent.yaml"),
            "--runs-dir",
            str(tmp_path / "runs"),
        ],
    )
    assert ran.exit_code == 0, ran.output
    assert "pass rate 100.0%" in ran.stdout


def test_init_refuses_to_overwrite_then_force_works(tmp_path: Path) -> None:
    runner.invoke(app, ["init", str(tmp_path)])
    again = runner.invoke(app, ["init", str(tmp_path)])
    assert again.exit_code == 2
    assert "refusing to overwrite" in again.stderr
    assert runner.invoke(app, ["init", str(tmp_path), "--force"]).exit_code == 0
