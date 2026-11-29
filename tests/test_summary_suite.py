import pytest
from tests.helpers.records import attempts

from agent_evals.stats import wilson_interval
from agent_evals.summary import summarize


def test_pooled_rate_and_interval() -> None:
    stats = summarize(attempts("a", "ppp") + attempts("b", "pf"))
    assert (stats.passes, stats.fails, stats.errors, stats.attempts) == (4, 1, 0, 5)
    assert stats.pass_rate == pytest.approx(0.8)
    assert (stats.ci_low, stats.ci_high) == wilson_interval(4, 5)


def test_task_mean_weights_tasks_equally() -> None:
    stats = summarize(attempts("a", "pppp") + attempts("b", "f"))
    assert stats.pass_rate == pytest.approx(0.8)
    assert stats.task_mean_pass_rate == pytest.approx(0.5)


def test_errors_do_not_enter_the_rate() -> None:
    stats = summarize(attempts("a", "pe"))
    assert stats.pass_rate == 1.0
    assert stats.errors == 1
    assert stats.scored == 1


def test_empty_and_all_error_runs_have_no_rate_and_full_interval() -> None:
    for records in ([], attempts("a", "ee")):
        stats = summarize(records)
        assert stats.pass_rate is None
        assert stats.task_mean_pass_rate is None
        assert (stats.ci_low, stats.ci_high) == (0.0, 1.0)


def test_tasks_are_included() -> None:
    assert [t.id for t in summarize(attempts("a", "p") + attempts("b", "f")).tasks] == ["a", "b"]
