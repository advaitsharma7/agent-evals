import pytest
from tests.helpers.records import attempts

from agent_evals.compare import classify, diff_tasks
from agent_evals.summary import TaskSummary, summarize_task


def task(task_id: str, statuses: str) -> TaskSummary:
    return summarize_task(task_id, attempts(task_id, statuses))


@pytest.mark.parametrize(
    ("base", "head", "kind"),
    [
        ("ppp", "fff", "regressed"),
        ("p", "f", "regressed"),
        ("fff", "ppp", "fixed"),
        ("pppp", "pfff", "regressed"),
        ("pppp", "pppf", "degraded"),
        ("pfff", "ppff", "fixed"),
        ("fffp", "fppp", "fixed"),
        ("fffff", "fffpf", "improved"),
        ("ppf", "ppf", "unchanged"),
        ("pp", "pe", "unchanged"),
    ],
)
def test_classification(base: str, head: str, kind: str) -> None:
    assert classify(task("t", base), task("t", head)).kind == kind


def test_exactly_at_threshold_counts_as_passing() -> None:
    assert classify(task("t", "pf"), task("t", "pf")).kind == "unchanged"
    assert classify(task("t", "pppp"), task("t", "ppff")).kind == "degraded"


def test_custom_threshold() -> None:
    diff = classify(task("t", "pppp"), task("t", "pfff"), pass_threshold=0.2)
    assert diff.kind == "degraded"


def test_all_error_side_is_unscored() -> None:
    assert classify(task("t", "pp"), task("t", "ee")).kind == "unscored"
    assert classify(task("t", "ee"), task("t", "pp")).kind == "unscored"


def test_added_and_removed() -> None:
    assert classify(None, task("n", "p")).kind == "added"
    assert classify(task("o", "p"), None).kind == "removed"


def test_delta() -> None:
    diff = classify(task("t", "pppp"), task("t", "pfff"))
    assert diff.delta == pytest.approx(-0.75)
    assert classify(None, task("n", "p")).delta is None


def test_diff_tasks_covers_both_sides_in_order() -> None:
    base = [task("a", "p"), task("gone", "p"), task("b", "p")]
    head = [task("b", "f"), task("new", "p"), task("a", "p")]
    assert [(d.task_id, d.kind) for d in diff_tasks(base, head)] == [
        ("b", "regressed"),
        ("new", "added"),
        ("a", "unchanged"),
        ("gone", "removed"),
    ]
