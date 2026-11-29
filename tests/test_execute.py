from pathlib import Path

from agent_evals.execute import execute_run
from agent_evals.loader import parse_suite
from agent_evals.models import AgentInput, AgentResult
from agent_evals.storage import RunStore

SUITE = parse_suite(
    """
name: demo
defaults: {repeats: 2}
tasks:
  - {id: a, input: x, tags: [t], checks: [{contains: ok}]}
  - {id: b, input: x, checks: [{contains: nope}]}
"""
)


class OkAgent:
    async def run(self, task_input: AgentInput) -> AgentResult:
        return AgentResult(output="ok")


async def go(store: RunStore, **kwargs: object):
    return await execute_run(
        SUITE, OkAgent(), "ok-agent", {"type": "python", "name": "ok-agent"}, store, **kwargs
    )


async def test_run_is_stored_with_metadata(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    summary = await go(store, judge_name="mock", seed=1)
    assert summary.suite_name == "demo"
    assert summary.agent_name == "ok-agent"
    assert summary.judge == "mock"
    assert (summary.stats.passes, summary.stats.fails) == (2, 2)
    assert store.load(summary.run_id) == summary
    assert len(store.load_attempts(summary.run_id)) == 4
    assert [r.run_id for r in store.list_runs()] == [summary.run_id]


async def test_run_id_embeds_time_and_config_hash(tmp_path: Path) -> None:
    summary = await go(RunStore(tmp_path))
    stamp, _, digest = summary.run_id.partition("Z-")
    assert len(stamp) == 15
    assert len(digest) == 6


async def test_git_commit_recorded_for_repo_path(tmp_path: Path) -> None:
    summary = await go(RunStore(tmp_path / "runs"), repo_path=str(Path.cwd()))
    assert summary.git_commit is not None
    assert len(summary.git_commit) == 40


async def test_run_without_git_has_no_commit(tmp_path: Path) -> None:
    summary = await go(RunStore(tmp_path / "runs"), repo_path=str(tmp_path))
    assert summary.git_commit is None


async def test_same_second_runs_get_distinct_ids(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    ids = {(await go(store)).run_id for _ in range(5)}
    assert len(ids) == 5
