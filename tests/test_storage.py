import json
from pathlib import Path

import pytest

from agent_evals.storage import RunStore, RunSummary, StorageError, read_summary
from agent_evals.summary import summarize
from tests.helpers.records import attempts


def make_summary(run_id: str = "20260101T000000Z-abc123") -> tuple[RunSummary, list]:
    records = attempts("a", "ppf", tags=["x"]) + attempts("b", "e")
    summary = RunSummary(
        run_id=run_id,
        created_at="2026-01-01T00:00:00+00:00",
        suite_name="demo",
        suite_hash="deadbeef",
        agent_name="toy",
        agent_config={"type": "python"},
        git_commit="f" * 40,
        stats=summarize(records),
    )
    return summary, records


def test_round_trip(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    summary, records = make_summary()
    store.save(summary, records)
    assert store.load_summary(summary.run_id) == summary
    assert store.load_attempts(summary.run_id) == records


def test_files_have_the_documented_layout(tmp_path: Path) -> None:
    summary, records = make_summary()
    directory = RunStore(tmp_path).save(summary, records)
    assert sorted(p.name for p in directory.iterdir()) == ["results.jsonl", "summary.json"]
    rows = [json.loads(line) for line in (directory / "results.jsonl").read_text().splitlines()]
    assert len(rows) == len(records)
    assert rows[0]["task_id"] == "a"


def test_pass_at_k_keys_survive_json_as_ints(tmp_path: Path) -> None:
    summary, records = make_summary()
    store = RunStore(tmp_path)
    store.save(summary, records)
    loaded = store.load_summary(summary.run_id)
    assert set(loaded.stats.tasks[0].pass_at_k) == {1, 2, 3}


def test_refuses_to_overwrite_a_run(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    summary, records = make_summary()
    store.save(summary, records)
    with pytest.raises(FileExistsError):
        store.save(summary, records)


def test_read_summary_from_any_path(tmp_path: Path) -> None:
    summary, records = make_summary()
    directory = RunStore(tmp_path).save(summary, records)
    assert read_summary(directory / "summary.json").run_id == summary.run_id


def test_missing_and_corrupt_files_raise_storage_error(tmp_path: Path) -> None:
    with pytest.raises(StorageError, match="cannot read"):
        RunStore(tmp_path).load_summary("nope")
    bad = tmp_path / "summary.json"
    bad.write_text("{not json")
    with pytest.raises(StorageError, match="not a valid run summary"):
        read_summary(bad)
