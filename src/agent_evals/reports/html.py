"""Self-contained static HTML report (inline CSS, no scripts, no external requests)."""

from __future__ import annotations

from html import escape

from agent_evals.reports.fmt import interval, ms, pct, usd
from agent_evals.results import AttemptRecord
from agent_evals.storage import RunSummary

_CSS = """
body{font:15px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:60rem;padding:0 1rem}
h1{font-size:1.5rem}h2{margin-top:2rem;font-size:1.2rem;border-bottom:1px solid #ddd}
.cards{display:flex;flex-wrap:wrap;gap:.75rem}
.card{border:1px solid #ddd;border-radius:6px;padding:.6rem 1rem;min-width:9rem}
.card b{display:block;font-size:1.4rem}
table{border-collapse:collapse;width:100%;margin:.5rem 0}
th,td{border-bottom:1px solid #eee;padding:.3rem .5rem;text-align:left;vertical-align:top}
.pass{color:#0a7a2f}.fail{color:#b3261e}.error{color:#9a6700}
pre{background:#f6f6f6;padding:.5rem;white-space:pre-wrap;word-break:break-word;border-radius:4px}
details{margin:.4rem 0}summary{cursor:pointer}
code{background:#f0f0f0;padding:0 .25rem;border-radius:3px}
"""


def _card(label: str, value: str) -> str:
    return f'<div class="card">{escape(label)}<b>{escape(value)}</b></div>'


def _summary_section(summary: RunSummary) -> str:
    stats = summary.stats
    cards = [
        _card("Pass rate", pct(stats.pass_rate)),
        _card("95% interval", interval(stats.ci_low, stats.ci_high)),
        _card("Pass / fail / error", f"{stats.passes} / {stats.fails} / {stats.errors}"),
        _card("Latency p50 / p95", f"{ms(stats.latency_p50_ms)} / {ms(stats.latency_p95_ms)}"),
        _card("Cost", usd(stats.total_cost_usd)),
    ]
    meta = (
        f"Run <code>{escape(summary.run_id)}</code> at {escape(summary.created_at)}; "
        f"agent commit <code>{escape(summary.git_commit or 'unknown')}</code>; "
        f"judge: {escape(summary.judge or 'none')}"
    )
    return f'<p>{meta}</p>\n<div class="cards">{"".join(cards)}</div>'


def _tag_section(summary: RunSummary) -> str:
    if not summary.stats.tags:
        return ""
    rows = "".join(
        f"<tr><td>{escape(t.tag)}</td><td>{t.tasks}</td><td>{pct(t.pass_rate)}</td>"
        f"<td>{escape(interval(t.ci_low, t.ci_high))}</td></tr>"
        for t in summary.stats.tags
    )
    return (
        "<h2>By tag</h2><table><tr><th>Tag</th><th>Tasks</th><th>Pass rate</th>"
        f"<th>95% interval</th></tr>{rows}</table>"
    )


def run_html(summary: RunSummary, attempts: list[AttemptRecord]) -> str:
    title = f"{summary.suite_name} with {summary.agent_name}"
    body = "\n".join(part for part in (_summary_section(summary), _tag_section(summary)) if part)
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        f"<title>agent-evals: {escape(title)}</title><style>{_CSS}</style></head>\n"
        f"<body><h1>{escape(title)}</h1>\n{body}\n</body></html>\n"
    )
