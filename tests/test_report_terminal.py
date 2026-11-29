import io

from rich.console import Console
from tests.helpers.records import attempts
from tests.helpers.runs import sample_run
from tests.helpers.summaries import run_summary

from agent_evals.compare import compare_runs
from agent_evals.reports.terminal import print_comparison, print_failures, print_run
from agent_evals.storage import RunSummary
from agent_evals.summary import summarize


def capture() -> tuple[Console, io.StringIO]:
    buffer = io.StringIO()
    return Console(file=buffer, width=120, color_system=None), buffer


def test_print_run_shows_headline_tasks_and_tags() -> None:
    records = attempts("alpha", "ppf", tags=["core"]) + attempts("beta", "e")
    summary = RunSummary(
        run_id="rid",
        created_at="2026-01-01T00:00:00+00:00",
        suite_name="demo",
        suite_hash="h",
        agent_name="toy",
        stats=summarize(records),
    )
    console, buffer = capture()
    print_run(console, summary)
    out = buffer.getvalue()
    assert "demo with agent toy" in out
    assert "run id: rid" in out
    assert "pass rate 66.7%" in out
    assert "alpha" in out
    assert "beta" in out
    assert "by tag" in out
    assert "core" in out


def test_print_comparison_lists_only_changed_tasks() -> None:
    comparison = compare_runs(
        run_summary("base", {"a": "p", "b": "p", "c": "f"}),
        run_summary("head", {"a": "p", "b": "f", "c": "p"}),
    )
    console, buffer = capture()
    print_comparison(console, comparison)
    out = buffer.getvalue()
    assert "base -> head" in out
    assert "regressed" in out
    assert "fixed" in out
    assert "overlapping" in out
    assert "│ a " not in out


def test_print_comparison_without_changes() -> None:
    comparison = compare_runs(run_summary("b", {"a": "p"}), run_summary("h", {"a": "p"}))
    console, buffer = capture()
    print_comparison(console, comparison)
    assert "no per-task changes" in buffer.getvalue()


def test_print_failures_lists_reasons_and_errors() -> None:
    _, records = sample_run()
    console, buffer = capture()
    print_failures(console, records)
    out = buffer.getvalue()
    assert "2 attempt(s) did not pass" in out
    assert "order-status#2" in out
    assert "output is missing 'shipped'" in out
    assert "flaky#1 agent error: HTTP 503 from agent" in out


def test_print_failures_is_silent_when_everything_passed() -> None:
    console, buffer = capture()
    print_failures(console, attempts("a", "pp"))
    assert buffer.getvalue() == ""


def test_print_failures_truncates() -> None:
    console, buffer = capture()
    print_failures(console, attempts("a", "f" * 12), limit=3)
    assert "... and 9 more" in buffer.getvalue()
