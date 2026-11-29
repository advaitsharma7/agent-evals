"""Markdown rendering of a comparison, suitable for PR comments and job summaries."""

from __future__ import annotations

from agent_evals.compare import Comparison, TaskDiff
from agent_evals.reports.fmt import (
    interval,
    md_escape,
    ms,
    pct,
    signed_ms,
    signed_pct,
    signed_usd,
    usd,
)

_LABELS = {
    "regressed": "REGRESSED",
    "fixed": "fixed",
    "degraded": "degraded",
    "improved": "improved",
    "added": "new",
    "removed": "removed",
    "unscored": "unscored (errors)",
}


def _verdict(comparison: Comparison) -> str:
    delta = comparison.rate_delta
    if delta is None:
        return "Not comparable: one run has no scored attempts."
    if comparison.intervals_overlap:
        return (
            f"Pass rate moved {signed_pct(delta)}. The 95% intervals overlap, so this "
            "is within what noise at this sample size can produce."
        )
    direction = "dropped" if delta < 0 else "rose"
    return f"Pass rate {direction} {signed_pct(delta)} and the 95% intervals do not overlap."


def _flip_rows(diffs: list[TaskDiff]) -> list[str]:
    rows = ["| Task | Change | Base | Head |", "|---|---|---|---|"]
    for diff in diffs:
        label = _LABELS.get(diff.kind, diff.kind)
        task = f"`{md_escape(diff.task_id)}`"
        rows.append(f"| {task} | {label} | {pct(diff.base_rate)} | {pct(diff.head_rate)} |")
    return rows


def comparison_markdown(comparison: Comparison) -> str:
    lines = [
        f"## agent-evals: `{comparison.base_id}` -> `{comparison.head_id}`",
        "",
        _verdict(comparison),
        "",
        "| | Base | Head | Change |",
        "|---|---|---|---|",
        f"| Pass rate | {pct(comparison.base_rate)} | {pct(comparison.head_rate)} "
        f"| {signed_pct(comparison.rate_delta)} |",
        f"| 95% interval | {interval(*comparison.base_ci)} | {interval(*comparison.head_ci)} | |",
        f"| Errored attempts | {comparison.base_errors} | {comparison.head_errors} | |",
        f"| Latency p50 | {ms(comparison.latency_p50_ms[0])} | {ms(comparison.latency_p50_ms[1])} "
        f"| {signed_ms(Comparison.change(comparison.latency_p50_ms))} |",
        f"| Latency p95 | {ms(comparison.latency_p95_ms[0])} | {ms(comparison.latency_p95_ms[1])} "
        f"| {signed_ms(Comparison.change(comparison.latency_p95_ms))} |",
        f"| Total cost | {usd(comparison.total_cost_usd[0])} | {usd(comparison.total_cost_usd[1])} "
        f"| {signed_usd(Comparison.change(comparison.total_cost_usd))} |",
        f"| Total tokens | {comparison.total_tokens[0]:,} | {comparison.total_tokens[1]:,} "
        f"| {comparison.total_tokens[1] - comparison.total_tokens[0]:+,} |",
    ]
    changed = [d for d in comparison.tasks if d.kind != "unchanged"]
    if changed:
        order = ["regressed", "degraded", "unscored", "removed", "added", "improved", "fixed"]
        changed.sort(key=lambda d: order.index(d.kind))
        lines += ["", "### Task changes", "", *_flip_rows(changed)]
    else:
        lines += ["", "No per-task changes."]
    return "\n".join(lines) + "\n"
