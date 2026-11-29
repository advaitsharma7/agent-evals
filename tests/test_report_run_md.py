from tests.helpers.runs import sample_run

from agent_evals.reports.run_md import excerpt, run_markdown
from agent_evals.summary import summarize


def test_excerpt_collapses_whitespace_and_truncates() -> None:
    assert excerpt("a\n  b") == "a b"
    assert excerpt("x" * 500, limit=10) == "xxxxxxxxx…"


def test_header_and_headline_numbers() -> None:
    text = run_markdown(*sample_run())
    assert text.startswith("# demo with toy")
    assert "`20260101T000000Z-abc123`" in text
    assert "2 pass, 1 fail, 1 error" in text
    assert "Pass rate: **66.7%**" in text


def test_failures_come_before_the_task_table_with_reasons() -> None:
    text = run_markdown(*sample_run())
    assert text.index("## Failures") < text.index("## All tasks")
    assert "output is missing 'shipped'" in text
    assert "agent error: HTTP 503 from agent" in text
    assert "`solid`" in text.split("## All tasks")[1]
    assert "### `solid`" not in text


def test_output_excerpt_is_markdown_safe() -> None:
    text = run_markdown(*sample_run())
    assert "output: `I <b>cannot</b> find 'that' | order.`" in text


def test_tag_table_present_when_tags_exist() -> None:
    assert "| orders | 1 |" in run_markdown(*sample_run())


def test_all_green_run_reports_no_failures() -> None:
    summary, records = sample_run()
    passing = [r for r in records if r.passed]
    summary = summary.model_copy(update={"stats": summarize(passing)})
    assert "## Failures\n\nNone." in run_markdown(summary, passing)
