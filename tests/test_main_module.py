import subprocess
import sys


def test_python_dash_m_runs_the_cli() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "agent_evals", "--help"], capture_output=True, text=True, check=True
    )
    for command in ("run", "list", "show", "compare", "gate", "report", "init"):
        assert command in completed.stdout
