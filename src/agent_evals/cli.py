"""Command-line interface: ``agent-evals``."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from rich.console import Console

from agent_evals.agents.config import AgentConfigError, build_agent, load_agent_config
from agent_evals.checks.base import CheckConfigError
from agent_evals.execute import execute_run
from agent_evals.importing import ImportPathError
from agent_evals.judges.base import JudgeError
from agent_evals.judges.factory import PROVIDERS, build_judge
from agent_evals.loader import SuiteError, load_suite
from agent_evals.reports.terminal import print_run
from agent_evals.results import AttemptRecord
from agent_evals.storage import RunStore, StorageError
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
    except (
        SuiteError,
        AgentConfigError,
        CheckConfigError,
        ImportPathError,
        StorageError,
        JudgeError,
        TracingUnavailableError,
        ValueError,
    ) as exc:
        fail(str(exc))
    print_run(Console(), summary)
