from pathlib import Path

import pytest

from agent_evals.storage import RunStore, StorageError
from tests.test_storage_index import save


@pytest.fixture
def store(tmp_path: Path) -> RunStore:
    store = RunStore(tmp_path)
    for run_id in (
        "20260101T000001Z-aaaaaa",
        "20260101T000002Z-bbbbbb",
        "20260102T000003Z-bbbbcc",
    ):
        save(store, run_id)
    return store


def test_exact_id(store: RunStore) -> None:
    assert store.load("20260101T000001Z-aaaaaa").run_id == "20260101T000001Z-aaaaaa"


def test_unique_prefix(store: RunStore) -> None:
    assert store.resolve("20260102").name == "20260102T000003Z-bbbbcc"


def test_ambiguous_prefix_lists_candidates(store: RunStore) -> None:
    with pytest.raises(StorageError, match="ambiguous"):
        store.resolve("202601010000")


def test_unknown_run(store: RunStore) -> None:
    with pytest.raises(StorageError, match="no run matching"):
        store.resolve("zzz")


def test_latest_and_offsets(store: RunStore) -> None:
    assert store.resolve("latest").name == "20260102T000003Z-bbbbcc"
    assert store.resolve("latest~0").name == "20260102T000003Z-bbbbcc"
    assert store.resolve("latest~2").name == "20260101T000001Z-aaaaaa"


def test_latest_offset_out_of_range_and_malformed(store: RunStore) -> None:
    with pytest.raises(StorageError, match="only 3 run"):
        store.resolve("latest~3")
    with pytest.raises(StorageError, match="bad run reference"):
        store.resolve("latest~x")


def test_paths_to_directory_or_summary_file(store: RunStore, tmp_path: Path) -> None:
    directory = tmp_path / "20260101T000001Z-aaaaaa"
    other = RunStore(tmp_path / "elsewhere")
    assert other.resolve(str(directory)) == directory
    assert other.resolve(str(directory / "summary.json")) == directory


def test_latest_on_empty_store(tmp_path: Path) -> None:
    with pytest.raises(StorageError, match="only 0 run"):
        RunStore(tmp_path).resolve("latest")


def test_load_accepts_any_summary_file_such_as_a_committed_baseline(
    store: RunStore, tmp_path: Path
) -> None:
    baseline = tmp_path / "baseline.json"
    baseline.write_text((store.resolve("latest") / "summary.json").read_text())
    loaded = RunStore(tmp_path / "elsewhere").load(str(baseline))
    assert loaded.run_id == "20260102T000003Z-bbbbcc"
