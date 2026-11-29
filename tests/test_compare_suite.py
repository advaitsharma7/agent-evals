import pytest
from tests.helpers.summaries import run_summary

from agent_evals.compare import compare_runs


def test_suite_delta_and_ids() -> None:
    base = run_summary("base", {"a": "ppp", "b": "ppp"})
    head = run_summary("head", {"a": "ppp", "b": "pff"})
    comparison = compare_runs(base, head)
    assert (comparison.base_id, comparison.head_id) == ("base", "head")
    assert comparison.base_rate == 1.0
    assert comparison.head_rate == pytest.approx(4 / 6)
    assert comparison.rate_delta == pytest.approx(-1 / 3)


def test_small_samples_overlap() -> None:
    base = run_summary("base", {"a": "p", "b": "p"})
    head = run_summary("head", {"a": "p", "b": "f"})
    assert compare_runs(base, head).intervals_overlap


def test_large_clear_drop_does_not_overlap() -> None:
    base = run_summary("base", {f"t{i}": "ppp" for i in range(20)})
    head = run_summary("head", {f"t{i}": "fff" for i in range(20)})
    assert not compare_runs(base, head).intervals_overlap


def test_identical_runs_overlap_and_have_zero_delta() -> None:
    base = run_summary("base", {"a": "pf"})
    head = run_summary("head", {"a": "pf"})
    comparison = compare_runs(base, head)
    assert comparison.intervals_overlap
    assert comparison.rate_delta == 0


def test_error_counts_are_carried() -> None:
    comparison = compare_runs(run_summary("b", {"a": "pp"}), run_summary("h", {"a": "pee"}))
    assert (comparison.base_errors, comparison.head_errors) == (0, 2)


def test_unscored_head_has_no_delta() -> None:
    comparison = compare_runs(run_summary("b", {"a": "pp"}), run_summary("h", {"a": "ee"}))
    assert comparison.rate_delta is None


def test_of_kind_filters_diffs() -> None:
    base = run_summary("b", {"a": "p", "b": "f", "c": "p"})
    head = run_summary("h", {"a": "f", "b": "p", "c": "p"})
    comparison = compare_runs(base, head)
    assert [d.task_id for d in comparison.of_kind("regressed")] == ["a"]
    assert [d.task_id for d in comparison.of_kind("fixed")] == ["b"]
    assert [d.task_id for d in comparison.of_kind("regressed", "fixed")] == ["a", "b"]
