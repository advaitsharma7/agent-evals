import re

from tests.helpers.runs import sample_run

from agent_evals.reports.html import run_html
from agent_evals.summary import summarize


def test_document_is_self_contained() -> None:
    page = run_html(*sample_run())
    assert page.startswith("<!DOCTYPE html>")
    assert "<script" not in page
    assert not re.search(r"(src|href)=[\"']https?:", page)
    assert "url(" not in page
    assert "@import" not in page


def test_title_summary_and_meta() -> None:
    page = run_html(*sample_run())
    assert "<title>agent-evals: demo with toy</title>" in page
    assert "<b>66.7%</b>" in page
    assert "2 / 1 / 1" in page
    assert "20260101T000000Z-abc123" in page


def test_tag_table() -> None:
    assert "<h2>By tag</h2>" in run_html(*sample_run())


def test_values_are_escaped() -> None:
    summary, records = sample_run()
    summary = summary.model_copy(update={"suite_name": "<script>alert(1)</script>"})
    page = run_html(summary, records)
    assert "<script>alert(1)" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_failures_section_precedes_all_tasks_and_is_open() -> None:
    page = run_html(*sample_run())
    assert page.index("<h2>Failures</h2>") < page.index("<h2>All tasks</h2>")
    failures = page.split("<h2>All tasks</h2>")[0]
    assert "<details open>" in failures
    assert "output is missing &#x27;shipped&#x27;" in failures
    assert "agent error: HTTP 503 from agent" in failures
    assert "<code>solid</code>" not in failures


def test_all_tasks_lists_every_task_collapsed() -> None:
    tasks = run_html(*sample_run()).split("<h2>All tasks</h2>")[1]
    for task_id in ("order-status", "flaky", "solid"):
        assert f"<code>{task_id}</code>" in tasks
    assert "<details open>" not in tasks


def test_agent_output_is_escaped_not_interpreted() -> None:
    page = run_html(*sample_run())
    assert "I &lt;b&gt;cannot&lt;/b&gt; find" in page
    assert "<b>cannot</b>" not in page


def test_all_green_run_has_no_failures() -> None:
    summary, records = sample_run()
    passing = [r for r in records if r.passed]
    summary = summary.model_copy(update={"stats": summarize(passing)})
    assert "<h2>Failures</h2><p>None.</p>" in run_html(summary, passing)
