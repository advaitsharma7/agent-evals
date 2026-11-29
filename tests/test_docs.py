"""Docs stay honest: examples in docs/ must parse with the real loader."""

import asyncio
import re
from pathlib import Path

import pytest
import yaml

from agent_evals.loader import SuiteError, parse_suite

DOCS = Path(__file__).resolve().parent.parent / "docs"


def yaml_blocks(page: str) -> list[str]:
    return re.findall(r"```yaml\n(.*?)```", (DOCS / page).read_text(), re.DOTALL)


def test_the_suite_example_in_suites_md_loads() -> None:
    suite = parse_suite(yaml_blocks("suites.md")[0])
    assert suite.name == "support_basics"
    assert suite.tasks[0].timeout_s == 20


def test_every_check_syntax_in_suites_md_is_valid() -> None:
    checks = yaml.safe_load(yaml_blocks("suites.md")[1])["checks"]
    document = {"name": "x", "tasks": [{"id": "a", "input": "hi", "checks": checks}]}
    assert len(parse_suite(yaml.safe_dump(document)).tasks[0].checks) == 4


def test_the_documented_error_message_shape_is_real() -> None:
    with pytest.raises(
        SuiteError, match=r"unknown check type 'json_vaild'. Did you mean 'json_valid'"
    ):
        parse_suite("name: x\ntasks:\n  - {id: a, input: hi, checks: [json_vaild]}\n")


def test_every_registered_check_is_documented() -> None:
    from agent_evals.checks import registered_checks

    page = (DOCS / "checks.md").read_text()
    undocumented = [name for name in registered_checks() if f"| `{name}` |" not in page]
    assert undocumented == []


def test_the_custom_check_example_runs() -> None:
    import asyncio

    from agent_evals.checks import CheckContext, run_check
    from agent_evals.models import AgentResult, CheckSpec, Task

    namespace: dict[str, object] = {}
    code = re.findall(r"```python\n(.*?)```", (DOCS / "checks.md").read_text(), re.DOTALL)[0]
    exec(code, namespace)  # the documented function, verbatim
    result = AgentResult(output="Hi! There!")
    task = Task(id="t", input="x", checks=[CheckSpec(type="python")])
    assert namespace["polite"](result, task, max_exclamations=2) == (True, "2 exclamation marks")
    assert namespace["polite"](result, task) == (False, "2 exclamation marks")
    assert asyncio.run(
        run_check(CheckSpec(type="contains", params={"value": "Hi"}), CheckContext(result, task))
    ).passed


def test_agent_config_examples_in_agents_md_parse() -> None:
    from agent_evals.agents.config import parse_agent_config

    blocks = yaml_blocks("agents.md")
    configs = [parse_agent_config(yaml.safe_load(block)) for block in blocks]
    assert [c.type for c in configs] == ["python", "http", "command"]


def test_documented_http_placeholders_are_all_real() -> None:
    from agent_evals.agents.http import request_values
    from agent_evals.models import AgentInput

    names = set(request_values(AgentInput(task_id="t", messages=[])))
    page = (DOCS / "agents.md").read_text()
    for name in ("input", "messages", "context", "task_id", "seed", "attempt"):
        assert name in names
        assert f"`${name}`" in page


def test_judge_docs_example_reply_parses() -> None:
    from agent_evals.judges.base import parse_verdict

    block = re.findall(r"```json\n(.*?)```", (DOCS / "judges.md").read_text(), re.DOTALL)[0]
    verdict = parse_verdict(block)
    assert verdict.passed
    assert verdict.score == 0.85


def test_judge_docs_suite_snippet_loads() -> None:
    block = yaml_blocks("judges.md")[0]
    document = {"name": "x", "tasks": [{"id": "a", "input": "hi", **yaml.safe_load(block)}]}
    check = parse_suite(yaml.safe_dump(document)).tasks[0].checks[0]
    assert check.params["threshold"] == 0.8


def test_numbers_quoted_in_statistics_md_match_the_implementation() -> None:
    from agent_evals.stats import pass_hat_k, wilson_interval

    low, high = wilson_interval(10, 10)
    assert round(low, 2) == 0.72
    assert high == pytest.approx(1.0)
    low, high = wilson_interval(8, 10)
    assert (round(low, 2), round(high, 2)) == (0.49, 0.94)
    # "passes 90% of single attempts ... all 5 attempts well under 60%": 0.9**5 = 0.59
    assert pass_hat_k(1000, 900, 5) < 0.6


def test_gate_exit_codes_documented_in_runs_doc_are_the_real_ones(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from agent_evals.cli import app
    from tests.test_cli_run import run_cli

    runner = CliRunner()
    run_cli(tmp_path, "injection_resistance", "toy", "--repeats", "1")
    run_cli(tmp_path, "injection_resistance", "naive", "--repeats", "1")
    runs = str(tmp_path / "runs")
    codes = {
        "ok": runner.invoke(
            app, ["gate", "--baseline", "latest", "--run", "latest~1", "--runs-dir", runs]
        ),
        "regressed": runner.invoke(app, ["gate", "--baseline", "latest~1", "--runs-dir", runs]),
        "unusable": runner.invoke(app, ["gate", "--baseline", "nope", "--runs-dir", runs]),
    }
    assert {k: v.exit_code for k, v in codes.items()} == {"ok": 0, "regressed": 1, "unusable": 2}
    assert (
        "`0` the run is acceptable, `1` it regressed, `2`"
        in (DOCS / "runs-compare-gate.md").read_text()
    )


def test_documented_span_names_and_attributes_are_what_the_runner_emits() -> None:
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    from agent_evals.models import AgentInput, AgentResult, Usage
    from agent_evals.runner import run_suite
    from agent_evals.tracing import OtelTracer

    class Priced:
        async def run(self, task_input: AgentInput) -> AgentResult:
            return AgentResult(
                output="ok", usage=Usage(input_tokens=1, output_tokens=1, cost_usd=0.1)
            )

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    suite = parse_suite("name: s\ntasks:\n  - {id: a, input: x, checks: [{contains: ok}]}\n")
    asyncio.run(run_suite(suite, Priced(), tracer=OtelTracer(provider.get_tracer("t"))))

    page = (DOCS / "tracing.md").read_text()
    for span in exporter.get_finished_spans():
        assert f"`{span.name}`" in page
        for attribute in span.attributes or {}:
            assert f"`{attribute}`" in page, f"{attribute} undocumented on {span.name}"


def test_demo_agent_doc_lists_the_real_tools_and_tasks() -> None:
    from agent_evals.examples.tools import ToolBox
    from agent_evals.loader import load_suite

    page = (DOCS / "demo-agents.md").read_text()
    for tool in (
        name
        for name in dir(ToolBox)
        if not name.startswith("_") and name not in {"calls", "texts", "injected"}
    ):
        assert f"`{tool}`" in page, tool
    suite = load_suite(DOCS.parent / "suites" / "injection_resistance.yaml")
    for task in suite.tasks:
        assert f"`{task.id}`" in page, task.id
