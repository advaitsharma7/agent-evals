"""Rich terminal tables for run summaries and comparisons."""

from __future__ import annotations

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from agent_evals.compare import Comparison
from agent_evals.reports.fmt import (
    interval,
    ms,
    pct,
    signed_ms,
    signed_pct,
    signed_usd,
    usd,
)
from agent_evals.results import AttemptRecord
from agent_evals.storage import RunSummary

_KIND_STYLE = {
    "regressed": "bold red",
    "degraded": "red",
    "unscored": "yellow",
    "removed": "yellow",
    "added": "cyan",
    "improved": "green",
    "fixed": "bold green",
}


def print_run(console: Console, summary: RunSummary) -> None:
    """Headline numbers, then one row per task."""
    stats = summary.stats
    console.print(f"[bold]{summary.suite_name}[/bold] with agent [bold]{summary.agent_name}[/bold]")
    console.print(f"run id: {summary.run_id}")
    console.print(
        f"pass rate {pct(stats.pass_rate)} {interval(stats.ci_low, stats.ci_high)} "
        f"({stats.passes} pass, {stats.fails} fail, {stats.errors} error "
        f"across {stats.attempts} attempts)"
    )
    console.print(
        f"latency p50 {ms(stats.latency_p50_ms)}, p95 {ms(stats.latency_p95_ms)}; "
        f"cost {usd(stats.total_cost_usd)}"
    )
    table = Table(show_header=True, header_style="bold")
    table.add_column("task")
    table.add_column("pass", justify="right")
    table.add_column("fail", justify="right")
    table.add_column("err", justify="right")
    table.add_column("rate", justify="right")
    for task in stats.tasks:
        style = "red" if task.fails else ("yellow" if task.errors else "")
        table.add_row(
            task.id,
            str(task.passes),
            str(task.fails),
            str(task.errors),
            pct(task.pass_rate),
            style=style,
        )
    console.print(table)
    if stats.tags:
        tags = Table(show_header=True, header_style="bold", title="by tag")
        tags.add_column("tag")
        tags.add_column("tasks", justify="right")
        tags.add_column("rate", justify="right")
        tags.add_column("95% interval", justify="right")
        for tag in stats.tags:
            tags.add_row(
                tag.tag, str(tag.tasks), pct(tag.pass_rate), interval(tag.ci_low, tag.ci_high)
            )
        console.print(tags)


def print_comparison(console: Console, comparison: Comparison) -> None:
    """Suite delta first, then the tasks whose result moved."""
    console.print(f"[bold]{comparison.base_id}[/bold] -> [bold]{comparison.head_id}[/bold]")
    console.print(
        f"pass rate {pct(comparison.base_rate)} -> {pct(comparison.head_rate)} "
        f"({signed_pct(comparison.rate_delta)}); intervals "
        f"{interval(*comparison.base_ci)} vs {interval(*comparison.head_ci)}, "
        f"{'overlapping' if comparison.intervals_overlap else 'NOT overlapping'}"
    )
    console.print(
        f"latency p50 {signed_ms(Comparison.change(comparison.latency_p50_ms))}, "
        f"p95 {signed_ms(Comparison.change(comparison.latency_p95_ms))}; "
        f"cost {signed_usd(Comparison.change(comparison.total_cost_usd))}; "
        f"tokens {comparison.total_tokens[1] - comparison.total_tokens[0]:+,}"
    )
    changed = [d for d in comparison.tasks if d.kind != "unchanged"]
    if not changed:
        console.print("no per-task changes")
        return
    table = Table(show_header=True, header_style="bold")
    table.add_column("task")
    table.add_column("change")
    table.add_column("base", justify="right")
    table.add_column("head", justify="right")
    for diff in changed:
        table.add_row(
            diff.task_id,
            diff.kind,
            pct(diff.base_rate),
            pct(diff.head_rate),
            style=_KIND_STYLE.get(diff.kind, ""),
        )
    console.print(table)


def print_failures(console: Console, attempts: list[AttemptRecord], limit: int = 10) -> None:
    """Why attempts did not pass: failed checks, or the adapter error."""
    problems = [a for a in attempts if not a.passed]
    if not problems:
        return
    console.print(f"\n[bold]{len(problems)} attempt(s) did not pass[/bold]")
    for attempt in problems[:limit]:
        label = f"{attempt.task_id}#{attempt.repeat + 1}"
        if attempt.result.error:
            console.print(f"  [yellow]{label}[/yellow] agent error: {escape(attempt.result.error)}")
        for check in attempt.checks:
            if not check.passed:
                console.print(
                    f"  [red]{label}[/red] {check.check} ({check.status}): {check.reason}"
                )
    if len(problems) > limit:
        console.print(f"  ... and {len(problems) - limit} more (see the HTML report)")
