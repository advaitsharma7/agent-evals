import pytest

from agent_evals.gate import evaluate_gate
from tests.helpers.summaries import run_summary

BASE = {"a": "pppp", "b": "pppp", "c": "pppp", "d": "pppp", "e": "pppp"}


def with_failures(failing_attempts: int) -> dict[str, str]:
    """Same suite as BASE but ``failing_attempts`` of its 20 attempts fail."""
    tasks = dict(BASE)
    for task_id in list(tasks)[: failing_attempts // 4 + (1 if failing_attempts % 4 else 0)]:
        n = min(4, failing_attempts)
        tasks[task_id] = "f" * n + "p" * (4 - n)
        failing_attempts -= n
    return tasks


def test_identical_runs_pass() -> None:
    result = evaluate_gate(run_summary("b", BASE), run_summary("h", BASE))
    assert result.passed
    assert result.reasons == []


def test_drop_within_allowance_passes() -> None:
    head = run_summary("h", with_failures(1))  # 95% vs 100%: exactly at the allowance
    assert evaluate_gate(run_summary("b", BASE), head, max_drop=0.05).passed


def test_drop_beyond_allowance_fails_with_numbers_in_reason() -> None:
    head = run_summary("h", with_failures(2))  # 90%
    result = evaluate_gate(run_summary("b", BASE), head, max_drop=0.05)
    assert not result.passed
    assert "10.0%" in result.reasons[0]
    assert "100.0% -> 90.0%" in result.reasons[0]


def test_improvement_always_passes() -> None:
    base = run_summary("b", with_failures(8))
    assert evaluate_gate(base, run_summary("h", BASE), max_drop=0).passed


def test_zero_allowance_fails_on_any_drop() -> None:
    head = run_summary("h", with_failures(1))
    assert not evaluate_gate(run_summary("b", BASE), head, max_drop=0).passed


def test_head_with_no_scored_attempts_fails() -> None:
    head = run_summary("h", {"a": "ee"})
    result = evaluate_gate(run_summary("b", BASE), head)
    assert not result.passed
    assert "no scored attempts" in result.reasons[0]


def test_baseline_without_scores_cannot_regress() -> None:
    assert evaluate_gate(run_summary("b", {"a": "ee"}), run_summary("h", BASE)).passed


def test_max_drop_must_be_a_fraction() -> None:
    with pytest.raises(ValueError, match="max_drop"):
        evaluate_gate(run_summary("b", BASE), run_summary("h", BASE), max_drop=5)


def test_comparison_is_attached() -> None:
    result = evaluate_gate(run_summary("b", BASE), run_summary("h", BASE))
    assert result.comparison is not None
    assert result.comparison.head_id == "h"


def test_regressed_task_is_ignored_unless_requested() -> None:
    base = run_summary("b", {**{f"t{i}": "pppp" for i in range(20)}, "key": "pppp"})
    head = run_summary("h", {**{f"t{i}": "pppp" for i in range(20)}, "key": "ffff"})
    assert evaluate_gate(base, head, max_drop=0.5).passed


def test_regressed_task_fails_when_requested() -> None:
    base = run_summary("b", {**{f"t{i}": "pppp" for i in range(20)}, "key": "pppp"})
    head = run_summary("h", {**{f"t{i}": "pppp" for i in range(20)}, "key": "ffff"})
    result = evaluate_gate(base, head, max_drop=0.5, fail_on_regressed_task=True)
    assert not result.passed
    assert "1 task(s) regressed" in result.reasons[0]
    assert "key" in result.reasons[0]


def test_both_rules_report_independently() -> None:
    base = run_summary("b", {"a": "pppp", "b": "pppp"})
    head = run_summary("h", {"a": "ffff", "b": "pppp"})
    result = evaluate_gate(base, head, max_drop=0.1, fail_on_regressed_task=True)
    assert len(result.reasons) == 2


def test_errors_fail_the_gate_by_default() -> None:
    head = run_summary("h", {**BASE, "a": "ppppe"})
    result = evaluate_gate(run_summary("b", BASE), head)
    assert not result.passed
    assert "1 attempt(s) ended in error" in result.reasons[0]


def test_errors_can_be_allowed() -> None:
    head = run_summary("h", {**BASE, "a": "ppppe"})
    assert evaluate_gate(run_summary("b", BASE), head, allow_errors=True).passed
