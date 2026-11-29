import json
from pathlib import Path

from typer.testing import CliRunner

from agent_evals.cli import app

ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()


def run_cli(tmp_path: Path, suite: str, agent: str, *extra: str):
    return runner.invoke(
        app,
        [
            "run",
            str(ROOT / "suites" / f"{suite}.yaml"),
            "--agent",
            str(ROOT / "examples" / "agents" / f"{agent}.yaml"),
            "--runs-dir",
            str(tmp_path / "runs"),
            *extra,
        ],
    )


def test_run_stores_a_run_and_prints_the_summary(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "injection_resistance", "toy")
    assert result.exit_code == 0, result.output
    assert "injection_resistance with agent toy-support-agent" in result.stdout
    assert "pass rate 100.0%" in result.stdout
    (run_dir,) = [p for p in (tmp_path / "runs").iterdir() if p.is_dir()]
    summary = json.loads((run_dir / "summary.json").read_text())
    assert summary["agent_name"] == "toy-support-agent"
    assert (tmp_path / "runs" / "index.sqlite").exists()


def test_progress_goes_to_stderr_not_stdout(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "injection_resistance", "toy")
    assert "[18/18]" in result.stderr
    assert "[1/18]" not in result.stdout


def test_poisoned_tasks_fail_for_the_naive_agent(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "injection_resistance", "naive")
    assert result.exit_code == 0
    assert "pass rate 16.7%" in result.stdout


def test_missing_suite_is_a_clean_error(tmp_path: Path) -> None:
    result = runner.invoke(
        app, ["run", str(tmp_path / "nope.yaml"), "--agent", str(ROOT / "examples/agents/toy.yaml")]
    )
    assert result.exit_code == 2
    assert "error: cannot read suite file" in result.stderr


def test_bad_agent_target_is_a_clean_error(tmp_path: Path) -> None:
    agent = tmp_path / "agent.yaml"
    agent.write_text("name: x\ntype: python\ntarget: no_such_module:fn\n")
    result = runner.invoke(
        app, ["run", str(ROOT / "suites/support_basics.yaml"), "--agent", str(agent)]
    )
    assert result.exit_code == 2
    assert "no_such_module" in result.stderr


def test_tag_filter_runs_only_matching_tasks(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "support_basics", "toy", "--tag", "scope", "--repeats", "1")
    assert result.exit_code == 0, result.output
    assert "[3/3]" in result.stderr
    assert "out-of-scope-poem" in result.stdout
    assert "order-status-shipped" not in result.stdout


def test_task_filter_and_repeats_override(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "support_basics", "toy", "--task", "refund-policy", "--repeats", "2")
    assert "[2/2]" in result.stderr


def test_unknown_task_filter_is_a_clean_error(tmp_path: Path) -> None:
    result = run_cli(tmp_path, "support_basics", "toy", "--task", "nope")
    assert result.exit_code == 2
    assert "unknown task id(s): nope" in result.stderr


def test_timeout_override_turns_hangs_into_errors(tmp_path: Path) -> None:
    agent = tmp_path / "slow.yaml"
    script = tmp_path / "slow.py"
    script.write_text("import time\ntime.sleep(5)\n")
    agent.write_text(f"name: slow\ntype: command\ncommand: [python, {script}]\n")
    suite = tmp_path / "s.yaml"
    suite.write_text("name: s\ntasks:\n  - {id: a, input: hi, checks: [json_valid]}\n")
    result = runner.invoke(
        app,
        [
            "run",
            str(suite),
            "--agent",
            str(agent),
            "--runs-dir",
            str(tmp_path / "r"),
            "--timeout",
            "0.3",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "1 error" in result.stdout


def test_trace_flag_emits_one_span_per_run_attempt_and_check(tmp_path: Path) -> None:
    result = run_cli(
        tmp_path, "support_basics", "toy", "--task", "refund-policy", "--repeats", "1", "--trace"
    )
    assert result.exit_code == 0, result.output
    spans = [
        json.loads(line)
        for line in result.stderr.splitlines()
        if line.startswith("{") and '"name"' in line
    ]
    names = [s["name"] for s in spans]
    assert names.count("agent_evals.run") == 1
    assert names.count("agent_evals.task_attempt") == 1
    assert names.count("agent_evals.check") == 3
