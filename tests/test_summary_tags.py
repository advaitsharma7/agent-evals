import pytest

from agent_evals.summary import summarize
from tests.helpers.records import attempts


def test_breakdown_pools_tasks_per_tag_sorted_by_name() -> None:
    records = (
        attempts("a", "pp", tags=["orders", "core"])
        + attempts("b", "pf", tags=["orders"])
        + attempts("c", "f", tags=["safety"])
    )
    tags = {t.tag: t for t in summarize(records).tags}
    assert list(tags) == ["core", "orders", "safety"]
    assert (tags["orders"].tasks, tags["orders"].passes, tags["orders"].fails) == (2, 3, 1)
    assert tags["orders"].pass_rate == pytest.approx(0.75)
    assert tags["safety"].pass_rate == 0.0


def test_tag_interval_is_wilson() -> None:
    tag = summarize(attempts("a", "pppp", tags=["x"])).tags[0]
    assert tag.ci_high == 1.0
    assert tag.ci_low == pytest.approx(0.5101, abs=1e-3)


def test_untagged_tasks_produce_no_tags() -> None:
    assert summarize(attempts("a", "p")).tags == []


def test_tag_with_only_errors_has_no_rate() -> None:
    tag = summarize(attempts("a", "ee", tags=["x"])).tags[0]
    assert tag.pass_rate is None
    assert tag.errors == 2
