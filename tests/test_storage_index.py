import sqlite3
from pathlib import Path

import pytest

from agent_evals.storage import RunStore, RunSummary
from agent_evals.summary import summarize
from tests.helpers.records import attempts


def save(
    store: RunStore, run_id: str, suite: str = "s", agent: str = "a", statuses: str = "pf"
) -> None:
    records = attempts("t", statuses)
    summary = RunSummary(
        run_id=run_id,
        created_at="2026-01-01T00:00:00+00:00",
        suite_name=suite,
        suite_hash="h",
        agent_name=agent,
        stats=summarize(records),
    )
    store.save(summary, records)


def test_saving_creates_the_sqlite_index(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    save(store, "20260101T000000Z-aaaaaa")
    with sqlite3.connect(tmp_path / "index.sqlite") as connection:
        rows = connection.execute("SELECT run_id, passes, fails, pass_rate FROM runs").fetchall()
    assert rows == [("20260101T000000Z-aaaaaa", 1, 1, 0.5)]


def test_list_runs_newest_first_with_filters(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    save(store, "20260101T000001Z-aaaaaa", suite="x", agent="toy")
    save(store, "20260101T000002Z-bbbbbb", suite="y", agent="toy")
    save(store, "20260101T000003Z-cccccc", suite="x", agent="naive")
    assert [r.run_id[-6:] for r in store.list_runs()] == ["cccccc", "bbbbbb", "aaaaaa"]
    assert [r.run_id[-6:] for r in store.list_runs(suite="x")] == ["cccccc", "aaaaaa"]
    assert [r.run_id[-6:] for r in store.list_runs(agent="toy", suite="x")] == ["aaaaaa"]
    assert len(store.list_runs(limit=2)) == 2


def test_list_runs_on_empty_store(tmp_path: Path) -> None:
    assert RunStore(tmp_path / "none").list_runs() == []


def test_rebuild_index_recovers_from_a_deleted_index(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    save(store, "20260101T000001Z-aaaaaa")
    save(store, "20260101T000002Z-bbbbbb")
    (tmp_path / "index.sqlite").unlink()
    assert store.rebuild_index() == 2
    assert len(store.list_runs()) == 2


def test_index_row_exposes_interval_and_errors(tmp_path: Path) -> None:
    store = RunStore(tmp_path)
    save(store, "20260101T000001Z-aaaaaa", statuses="ppe")
    (row,) = store.list_runs()
    assert (row.passes, row.errors) == (2, 1)
    assert 0 < row.ci_low < 1
    assert row.ci_high == pytest.approx(1.0)
