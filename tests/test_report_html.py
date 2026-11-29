import re

from tests.helpers.runs import sample_run

from agent_evals.reports.html import run_html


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
