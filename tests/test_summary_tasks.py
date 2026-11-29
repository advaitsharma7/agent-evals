import pytest

from agent_evals.summary import summarize_task, summarize_tasks
from tests.helpers.records import attempts


def test_counts_and_rate() -> None:
    summary = summarize_task("t", attempts("t", "ppfp"))
    assert (summary.passes, summary.fails, summary.errors) == (3, 1, 0)
    assert summary.pass_rate == 0.75
    assert summary.attempts == 4


def test_errors_are_excluded_from_rate_but_counted() -> None:
    summary = summarize_task("t", attempts("t", "pfee"))
    assert summary.pass_rate == 0.5
    assert summary.errors == 2
    assert summary.attempts == 4


def test_all_errors_has_no_rate() -> None:
    summary = summarize_task("t", attempts("t", "ee"))
    assert summary.pass_rate is None
    assert summary.pass_at_k == {}


def test_pass_at_k_and_pass_hat_k_per_task() -> None:
    summary = summarize_task("t", attempts("t", "ppf"))
    assert set(summary.pass_at_k) == {1, 2, 3}
    assert summary.pass_at_k[1] == pytest.approx(2 / 3)
    assert summary.pass_at_k[3] == 1.0
    assert summary.pass_hat_k[2] == pytest.approx(1 / 3)
    assert summary.pass_hat_k[3] == 0.0


def test_tags_come_from_the_attempts() -> None:
    assert summarize_task("t", attempts("t", "p", tags=["a", "b"])).tags == ["a", "b"]


def test_summarize_tasks_keeps_first_seen_order() -> None:
    records = attempts("zeta", "pp") + attempts("alpha", "f")
    assert [s.id for s in summarize_tasks(records)] == ["zeta", "alpha"]
