from pathlib import Path

from typer.testing import CliRunner

from agent_evals.cli import app

runner = CliRunner()

SUITE = """
name: judged
tasks:
  - id: a
    input: hello
    checks:
      - llm_judge: {rubric: be friendly}
"""
AGENT = "name: echo\ntype: python\ntarget: tests.helpers.user_agents:echo\n"


def invoke(tmp_path: Path, *extra: str):
    (tmp_path / "suite.yaml").write_text(SUITE)
    (tmp_path / "agent.yaml").write_text(AGENT)
    return runner.invoke(
        app,
        [
            "run",
            str(tmp_path / "suite.yaml"),
            "--agent",
            str(tmp_path / "agent.yaml"),
            "--runs-dir",
            str(tmp_path / "runs"),
            *extra,
        ],
    )


def test_without_a_judge_llm_judge_checks_are_errors_not_failures(tmp_path: Path) -> None:
    result = invoke(tmp_path)
    assert result.exit_code == 0
    assert "0 fail, 1 error" in result.stdout.replace("\n", " ")


def test_mock_judge_scores_the_check(tmp_path: Path) -> None:
    result = invoke(tmp_path, "--judge", "mock")
    assert result.exit_code == 0, result.output
    assert "pass rate 100.0%" in result.stdout


def test_real_judge_without_model_is_a_clean_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("AGENT_EVALS_JUDGE_MODEL", raising=False)
    result = invoke(tmp_path, "--judge", "anthropic")
    assert result.exit_code == 2
    assert "no judge model" in result.stderr


def test_unknown_judge_is_a_clean_error(tmp_path: Path) -> None:
    result = invoke(tmp_path, "--judge", "oracle")
    assert result.exit_code == 2
    assert "unknown judge provider" in result.stderr
