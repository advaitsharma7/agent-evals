import subprocess
from datetime import UTC, datetime
from pathlib import Path

from agent_evals.runinfo import config_hash, git_commit, make_run_id


def test_config_hash_is_stable_and_order_insensitive() -> None:
    assert config_hash({"a": 1, "b": 2}) == config_hash({"b": 2, "a": 1})
    assert config_hash({"a": 1}) != config_hash({"a": 2})
    assert len(config_hash("x")) == 8


def test_run_id_sorts_by_time_and_carries_hash_prefix() -> None:
    early = make_run_id(datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC), "abcdef123456")
    late = make_run_id(datetime(2026, 1, 2, 3, 4, 6, tzinfo=UTC), "000000")
    assert early == "20260102T030405Z-abcdef"
    assert early < late


def test_git_commit_reads_head(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git(
        "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "--allow-empty", "-qm", "x"
    )
    commit = git_commit(tmp_path)
    assert commit is not None
    assert len(commit) == 40


def test_git_commit_none_outside_a_repository(tmp_path: Path) -> None:
    assert git_commit(tmp_path) is None


def test_git_commit_none_for_missing_directory(tmp_path: Path) -> None:
    assert git_commit(tmp_path / "nope") is None
