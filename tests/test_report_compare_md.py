from tests.helpers.summaries import priced, run_summary

from agent_evals.compare import compare_runs
from agent_evals.reports.compare_md import comparison_markdown


def render(base: dict[str, str], head: dict[str, str], **kwargs: list) -> str:
    return comparison_markdown(
        compare_runs(run_summary("base-run", base, **kwargs), run_summary("head-run", head))
    )


def test_header_names_both_runs() -> None:
    text = render({"a": "p"}, {"a": "p"})
    assert text.startswith("## agent-evals: `base-run` -> `head-run`")


def test_regressions_are_listed_first_and_marked() -> None:
    text = render(
        {"a": "p", "b": "f", "c": "p"},
        {"a": "f", "b": "p", "c": "p"},
    )
    assert text.index("REGRESSED") < text.index("| fixed |")
    assert "| `a` | REGRESSED | 100.0% | 0.0% |" in text
    assert "`c`" not in text  # unchanged tasks are omitted


def test_no_changes_message() -> None:
    assert "No per-task changes." in render({"a": "p"}, {"a": "p"})


def test_overlap_is_explained_in_plain_words() -> None:
    assert "intervals overlap" in render({"a": "p", "b": "p"}, {"a": "p", "b": "f"})


def test_clear_drop_is_called_out() -> None:
    tasks = {f"t{i}": "ppp" for i in range(20)}
    text = render(tasks, {f"t{i}": "fff" for i in range(20)})
    assert "dropped -100.0 pp and the 95% intervals do not overlap" in text


def test_table_includes_rates_errors_and_cost() -> None:
    text = render(
        {"a": "pp"},
        {"a": "pe"},
        extra=[priced("a", 100, 0.01, 10)],
    )
    assert "| Pass rate | 100.0% | 100.0% |" in text
    assert "| Errored attempts | 0 | 1 |" in text
    assert "| Total cost |" in text


def test_task_ids_with_pipes_are_escaped() -> None:
    assert "`a\\|b`" in render({"a|b": "p"}, {"a|b": "f"})


def test_unscored_comparison_is_reported() -> None:
    assert "Not comparable" in render({"a": "ee"}, {"a": "pp"})
