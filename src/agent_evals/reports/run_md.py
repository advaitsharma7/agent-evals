"""Markdown report for a single run: summary, failures first, then every task."""

from __future__ import annotations

from collections import defaultdict

from agent_evals.reports.fmt import interval, md_escape, ms, pct, usd
from agent_evals.results import AttemptRecord
from agent_evals.storage import RunSummary

OUTPUT_LIMIT = 400


def excerpt(text: str, limit: int = OUTPUT_LIMIT) -> str:
    """Collapse whitespace and cut long agent output for display."""
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def group_by_task(attempts: list[AttemptRecord]) -> dict[str, list[AttemptRecord]]:
    grouped: dict[str, list[AttemptRecord]] = defaultdict(list)
    for attempt in attempts:
        grouped[attempt.task_id].append(attempt)
    return dict(grouped)


def _problem_lines(attempt: AttemptRecord) -> list[str]:
    if attempt.result.error is not None:
        return [f"agent error: {attempt.result.error}"]
    return [f"{c.check} ({c.status}): {c.reason}" for c in attempt.checks if not c.passed]


def run_markdown(summary: RunSummary, attempts: list[AttemptRecord]) -> str:
    stats = summary.stats
    lines = [
        f"# {summary.suite_name} with {summary.agent_name}",
        "",
        f"- Run: `{summary.run_id}` ({summary.created_at})",
        f"- Agent commit: `{summary.git_commit or 'unknown'}`",
        f"- Pass rate: **{pct(stats.pass_rate)}** (95% Wilson interval "
        f"{interval(stats.ci_low, stats.ci_high)}) over {stats.scored} scored attempts",
        f"- Outcomes: {stats.passes} pass, {stats.fails} fail, {stats.errors} error",
        f"- Latency: p50 {ms(stats.latency_p50_ms)}, p95 {ms(stats.latency_p95_ms)}",
        f"- Tokens: {stats.total_input_tokens:,} in, {stats.total_output_tokens:,} out; "
        f"cost {usd(stats.total_cost_usd)}",
    ]
    if stats.tags:
        lines += [
            "",
            "## By tag",
            "",
            "| Tag | Tasks | Pass rate | 95% interval |",
            "|---|---|---|---|",
        ]
        for tag in stats.tags:
            lines.append(
                f"| {md_escape(tag.tag)} | {tag.tasks} | {pct(tag.pass_rate)} "
                f"| {interval(tag.ci_low, tag.ci_high)} |"
            )
    grouped = group_by_task(attempts)
    problems = [t for t in stats.tasks if t.fails or t.errors]
    lines += ["", "## Failures", ""]
    if not problems:
        lines.append("None.")
    for task in sorted(problems, key=lambda t: (t.pass_rate is not None, t.pass_rate or 0)):
        lines.append(f"### `{task.id}` ({task.passes}/{task.scored} passed, {task.errors} error)")
        lines.append("")
        for attempt in grouped.get(task.id, []):
            if attempt.passed:
                continue
            lines.append(f"- attempt {attempt.repeat + 1} ({attempt.status}):")
            lines += [f"  - {md_escape(problem)}" for problem in _problem_lines(attempt)]
            if attempt.result.output:
                safe = excerpt(attempt.result.output).replace("`", "'")
                lines.append(f"  - output: `{safe}`")
        lines.append("")
    lines += [
        "## All tasks",
        "",
        "| Task | Pass | Fail | Error | Pass rate | pass^k (all repeats) |",
    ]
    lines.append("|---|---|---|---|---|---|")
    for task in stats.tasks:
        reliability = task.pass_hat_k.get(task.scored)
        lines.append(
            f"| `{md_escape(task.id)}` | {task.passes} | {task.fails} | {task.errors} "
            f"| {pct(task.pass_rate)} | {pct(reliability)} |"
        )
    return "\n".join(lines) + "\n"
