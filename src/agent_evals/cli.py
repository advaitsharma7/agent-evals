"""Command-line interface: ``agent-evals``."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from rich.console import Console
from rich.table import Table

from agent_evals.agents.config import AgentConfigError, build_agent, load_agent_config
from agent_evals.checks.base import CheckConfigError
from agent_evals.compare import compare_runs
from agent_evals.execute import execute_run
from agent_evals.gate import evaluate_gate
from agent_evals.importing import ImportPathError
from agent_evals.judges.base import JudgeError
from agent_evals.judges.factory import PROVIDERS, build_judge
from agent_evals.loader import SuiteError, load_suite
from agent_evals.reports.compare_md import comparison_markdown
from agent_evals.reports.fmt import interval, pct
from agent_evals.reports.html import run_html
from agent_evals.reports.run_md import run_markdown
from agent_evals.reports.terminal import print_comparison, print_failures, print_run
from agent_evals.results import AttemptRecord
from agent_evals.scaffold import write_scaffold
from agent_evals.storage import RunStore, StorageError, read_summary
from agent_evals.tracing import TracingUnavailableError, console_tracer, get_tracer

app = typer.Typer(
    name="agent-evals",
    help="Regression testing for LLM agents: run suites, compare runs, gate CI.",
    no_args_is_help=True,
    add_completion=False,
)

RunsDir = Annotated[Path, typer.Option("--runs-dir", help="Directory holding stored runs.")]


@app.callback()
def root() -> None:
    """Regression testing for LLM agents."""


USER_ERRORS = (
    SuiteError,
    AgentConfigError,
    CheckConfigError,
    ImportPathError,
    StorageError,
    JudgeError,
    TracingUnavailableError,
    ValueError,
)


def fail(message: str) -> NoReturn:
    typer.echo(f"error: {message}", err=True)
    raise typer.Exit(code=2)


def progress(done: int, total: int, record: AttemptRecord) -> None:
    label = f"{record.task_id}#{record.repeat + 1}"
    typer.echo(f"[{done}/{total}] {label} {record.status}", err=True)


@app.command()
def run(
    suite_path: Annotated[Path, typer.Argument(metavar="SUITE", help="Suite YAML file.")],
    agent: Annotated[Path, typer.Option("--agent", help="Agent config YAML file.")],
    runs_dir: RunsDir = Path("runs"),
    concurrency: Annotated[int, typer.Option(min=1, help="Attempts in flight at once.")] = 4,
    retries: Annotated[int, typer.Option(min=0, help="Retries after adapter errors.")] = 0,
    seed: Annotated[int | None, typer.Option(help="Base seed passed to agents.")] = None,
    repeats: Annotated[
        int | None, typer.Option(min=1, help="Override repeats for every task.")
    ] = None,
    timeout: Annotated[
        float | None, typer.Option(min=0.001, help="Per-attempt timeout in seconds.")
    ] = None,
    tag: Annotated[
        list[str] | None, typer.Option(help="Only run tasks with this tag (repeatable).")
    ] = None,
    task: Annotated[
        list[str] | None, typer.Option(help="Only run this task id (repeatable).")
    ] = None,
    judge: Annotated[
        str | None, typer.Option(help=f"Judge for llm_judge checks: {', '.join(PROVIDERS)}.")
    ] = None,
    judge_model: Annotated[
        str | None, typer.Option(help="Judge model name (or set AGENT_EVALS_JUDGE_MODEL).")
    ] = None,
    trace: Annotated[
        bool, typer.Option("--trace", help="Print OpenTelemetry spans to stderr as JSON lines.")
    ] = False,
) -> None:
    """Run a suite against an agent, store the run and print a summary."""
    try:
        suite = load_suite(suite_path).select(tags=tag, task_ids=task)
        suite = suite.with_overrides(repeats=repeats, timeout_s=timeout)
        built_judge = build_judge(judge, judge_model) if judge else None
        config = load_agent_config(agent)
        built = build_agent(config)
        summary = asyncio.run(
            execute_run(
                suite,
                built,
                agent_name=config.name,
                agent_config=config.model_dump(mode="json"),
                store=RunStore(runs_dir),
                judge=built_judge,
                judge_name=f"{judge}:{judge_model}" if judge_model else judge,
                repo_path=config.repo_path,
                concurrency=concurrency,
                retries=retries,
                seed=seed,
                on_attempt=progress,
                tracer=console_tracer() if trace else get_tracer(),
            )
        )
    except USER_ERRORS as exc:
        fail(str(exc))
    print_run(Console(), summary)


@app.command("list")
def list_runs(
    runs_dir: RunsDir = Path("runs"),
    suite: Annotated[str | None, typer.Option(help="Only runs of this suite.")] = None,
    agent: Annotated[str | None, typer.Option(help="Only runs of this agent.")] = None,
    limit: Annotated[int, typer.Option(min=1, help="Most recent runs to show.")] = 20,
    reindex: Annotated[
        bool, typer.Option(help="Rebuild index.sqlite from the run folders first.")
    ] = False,
) -> None:
    """List stored runs, newest first."""
    store = RunStore(runs_dir)
    if reindex:
        try:
            typer.echo(f"reindexed {store.rebuild_index()} run(s)", err=True)
        except USER_ERRORS as exc:
            fail(str(exc))
    rows = store.list_runs(suite=suite, agent=agent, limit=limit)
    if not rows:
        typer.echo("no runs found")
        return
    table = Table(show_header=True, header_style="bold")
    for column in ("run id", "suite", "agent", "pass rate", "95% interval", "errors", "commit"):
        table.add_column(column)
    for row in rows:
        table.add_row(
            row.run_id,
            row.suite_name,
            row.agent_name,
            pct(row.pass_rate),
            interval(row.ci_low, row.ci_high),
            str(row.errors),
            (row.git_commit or "")[:8],
        )
    Console().print(table)


@app.command()
def show(
    run_ref: Annotated[str, typer.Argument(metavar="RUN", help="Run id, prefix, latest or path.")],
    runs_dir: RunsDir = Path("runs"),
    failures: Annotated[int, typer.Option(min=0, help="Failing attempts to explain.")] = 10,
) -> None:
    """Show one stored run: summary, per-task results and why attempts failed."""
    store = RunStore(runs_dir)
    try:
        directory = store.resolve(run_ref)
        summary = read_summary(directory / "summary.json")
        attempts = store.load_attempts(directory.name) if failures else []
    except USER_ERRORS as exc:
        fail(str(exc))
    console = Console()
    print_run(console, summary)
    print_failures(console, attempts, limit=failures)


@app.command()
def compare(
    base: Annotated[str, typer.Argument(help="Baseline run (id, prefix, latest~N or path).")],
    head: Annotated[str, typer.Argument(help="Run to check against the baseline.")],
    runs_dir: RunsDir = Path("runs"),
    output_format: Annotated[str, typer.Option("--format", help="table or markdown.")] = "table",
    output: Annotated[Path | None, typer.Option(help="Write the output here, not stdout.")] = None,
    pass_threshold: Annotated[
        float, typer.Option(min=0, max=1, help="Pass rate at which a task counts as passing.")
    ] = 0.5,
) -> None:
    """Compare two runs: per-task flips, suite delta, cost and latency."""
    if output_format not in ("table", "markdown"):
        fail(f"unknown format {output_format!r}; use table or markdown")
    store = RunStore(runs_dir)
    try:
        comparison = compare_runs(store.load(base), store.load(head), pass_threshold)
    except USER_ERRORS as exc:
        fail(str(exc))
    if output_format == "markdown":
        text = comparison_markdown(comparison)
        if output is None:
            typer.echo(text, nl=False)
        else:
            output.write_text(text, encoding="utf-8")
        return
    if output is None:
        print_comparison(Console(), comparison)
        return
    with output.open("w", encoding="utf-8") as handle:
        print_comparison(Console(file=handle, width=120), comparison)


@app.command()
def gate(
    baseline: Annotated[
        str, typer.Option(help="Baseline run: id, prefix, latest~N, run dir or summary.json.")
    ],
    run_ref: Annotated[str, typer.Option("--run", help="Run to check.")] = "latest",
    runs_dir: RunsDir = Path("runs"),
    max_drop: Annotated[
        float, typer.Option(min=0, max=1, help="Largest allowed fall in pass rate (0-1).")
    ] = 0.05,
    fail_on_regressed_task: Annotated[
        bool, typer.Option(help="Also fail if any task flips from passing to failing.")
    ] = False,
    allow_errors: Annotated[
        bool, typer.Option(help="Do not fail on attempts that ended in error.")
    ] = False,
) -> None:
    """Exit non-zero when a run is worse than the baseline (for CI)."""
    store = RunStore(runs_dir)
    try:
        result = evaluate_gate(
            store.load(baseline),
            store.load(run_ref),
            max_drop=max_drop,
            fail_on_regressed_task=fail_on_regressed_task,
            allow_errors=allow_errors,
        )
    except USER_ERRORS as exc:
        fail(str(exc))
    comparison = result.comparison
    typer.echo(
        f"baseline {comparison.base_id}: {pct(comparison.base_rate)}  "
        f"run {comparison.head_id}: {pct(comparison.head_rate)}"
    )
    if result.passed:
        typer.echo("gate: PASS")
        return
    for reason in result.reasons:
        typer.echo(f"gate: FAIL - {reason}")
    raise typer.Exit(code=1)


@app.command()
def report(
    run_ref: Annotated[str, typer.Argument(metavar="RUN", help="Run id, prefix, latest or path.")],
    runs_dir: RunsDir = Path("runs"),
    output_format: Annotated[
        str, typer.Option("--format", help="html (self-contained file) or markdown.")
    ] = "html",
    output: Annotated[
        Path | None, typer.Option(help="Where to write it (default: inside the run directory).")
    ] = None,
) -> None:
    """Write a report for a run: failures first, then every task."""
    if output_format not in ("html", "markdown"):
        fail(f"unknown format {output_format!r}; use html or markdown")
    store = RunStore(runs_dir)
    try:
        directory = store.resolve(run_ref)
        summary = read_summary(directory / "summary.json")
        attempts = store.load_attempts(directory.name)
    except USER_ERRORS as exc:
        fail(str(exc))
    if output_format == "html":
        text, default_name = run_html(summary, attempts), "report.html"
    else:
        text, default_name = run_markdown(summary, attempts), "report.md"
    target = output or directory / default_name
    target.write_text(text, encoding="utf-8")
    typer.echo(f"wrote {target}")


@app.command()
def init(
    directory: Annotated[Path, typer.Argument(help="Where to create the starter files.")] = Path(
        "evals"
    ),
    force: Annotated[bool, typer.Option(help="Overwrite existing files.")] = False,
) -> None:
    """Scaffold a starter suite and agent config."""
    try:
        written = write_scaffold(directory, overwrite=force)
    except FileExistsError as exc:
        fail(str(exc))
    for path in written:
        typer.echo(f"created {path}")
    typer.echo(
        f"next: agent-evals run {directory / 'suite.yaml'} --agent {directory / 'agent.yaml'}"
    )
