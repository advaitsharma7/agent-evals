import pytest
from tests.helpers.records import attempt, attempts

from agent_evals.models import Usage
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


def test_latency_percentiles_over_measured_attempts() -> None:
    records = [attempt("a", latency_ms=ms) for ms in (100, 200, 300, 400)]
    records.append(attempt("a"))  # no measurement: ignored
    stats = summarize(records)
    assert stats.latency_p50_ms == pytest.approx(250)
    assert stats.latency_p95_ms == pytest.approx(385)


def test_no_latency_means_none() -> None:
    assert summarize(attempts("a", "p")).latency_p50_ms is None


def test_usage_totals_only_cover_reporting_attempts() -> None:
    records = [
        attempt("a", usage=Usage(input_tokens=10, output_tokens=5, cost_usd=0.01)),
        attempt("a", usage=Usage(input_tokens=20, output_tokens=None, cost_usd=0.02)),
        attempt("a"),
    ]
    stats = summarize(records)
    assert stats.usage_reported_attempts == 2
    assert (stats.total_input_tokens, stats.total_output_tokens) == (30, 5)
    assert stats.total_cost_usd == pytest.approx(0.03)


def test_cost_is_none_when_no_adapter_reports_it() -> None:
    stats = summarize([attempt("a", usage=Usage(input_tokens=1))])
    assert stats.total_cost_usd is None
