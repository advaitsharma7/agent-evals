import asyncio

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from agent_evals.loader import parse_suite
from agent_evals.models import AgentInput, AgentResult, ToolCall, Usage
from agent_evals.runner import run_suite
from agent_evals.tracing import OtelTracer

SUITE = """
name: demo
defaults: {repeats: 2}
tasks:
  - id: greet
    input: say hello
    tags: [basic]
    checks: [{contains: hello}]
  - id: lookup
    input: where is A1
    checks:
      - tool_called: lookup_order
      - not_contains: oops
    repeats: 1
"""


class ScriptedAgent:
    def __init__(self) -> None:
        self.inputs: list[AgentInput] = []

    async def run(self, task_input: AgentInput) -> AgentResult:
        self.inputs.append(task_input)
        if "hello" in task_input.text:
            return AgentResult(output="hello there")
        return AgentResult(output="shipped", tool_calls=[ToolCall(name="lookup_order")])


async def test_runs_each_task_for_its_repeats_in_order() -> None:
    agent = ScriptedAgent()
    records = await run_suite(parse_suite(SUITE), agent)
    assert [(r.task_id, r.repeat) for r in records] == [("greet", 0), ("greet", 1), ("lookup", 0)]
    assert [r.status for r in records] == ["pass", "pass", "pass"]
    assert records[0].tags == ["basic"]
    assert [c.check for c in records[2].checks] == ["tool_called", "not_contains"]


async def test_agent_receives_task_input_and_attempt_index() -> None:
    agent = ScriptedAgent()
    await run_suite(parse_suite(SUITE), agent)
    assert [i.attempt for i in agent.inputs] == [0, 1, 0]
    assert agent.inputs[0].messages[0].content == "say hello"


async def test_failed_check_marks_attempt_failed() -> None:
    class Silent:
        async def run(self, task_input: AgentInput) -> AgentResult:
            return AgentResult(output="nope")

    records = await run_suite(parse_suite(SUITE), Silent())
    assert {r.status for r in records} == {"fail"}


async def test_adapter_error_skips_checks_and_is_error() -> None:
    class Broken:
        async def run(self, task_input: AgentInput) -> AgentResult:
            return AgentResult(error="connection refused")

    records = await run_suite(parse_suite(SUITE), Broken())
    assert {r.status for r in records} == {"error"}
    assert all(r.checks == [] for r in records)


class SlowAgent:
    """Tracks concurrent calls; earlier tasks take longer, so completion order differs."""

    def __init__(self) -> None:
        self.active = 0
        self.peak = 0

    async def run(self, task_input: AgentInput) -> AgentResult:
        self.active += 1
        self.peak = max(self.peak, self.active)
        await asyncio.sleep(0.05 if task_input.task_id == "t0" else 0.01)
        self.active -= 1
        return AgentResult(output="ok")


def many_tasks(n: int) -> str:
    tasks = "\n".join(f"  - {{id: t{i}, input: x, checks: [{{contains: ok}}]}}" for i in range(n))
    return f"name: many\ntasks:\n{tasks}\n"


async def test_concurrency_limit_is_respected() -> None:
    agent = SlowAgent()
    await run_suite(parse_suite(many_tasks(8)), agent, concurrency=3)
    assert agent.peak == 3


async def test_concurrency_one_is_serial() -> None:
    agent = SlowAgent()
    await run_suite(parse_suite(many_tasks(4)), agent, concurrency=1)
    assert agent.peak == 1


async def test_output_order_is_deterministic_despite_completion_order() -> None:
    records = await run_suite(parse_suite(many_tasks(5)), SlowAgent(), concurrency=5)
    assert [r.task_id for r in records] == ["t0", "t1", "t2", "t3", "t4"]


async def test_invalid_concurrency_rejected() -> None:
    with pytest.raises(ValueError, match="concurrency"):
        await run_suite(parse_suite(many_tasks(1)), SlowAgent(), concurrency=0)


async def test_timeout_becomes_error_without_stalling_the_run() -> None:
    class Hangs:
        async def run(self, task_input: AgentInput) -> AgentResult:
            await asyncio.sleep(30)
            return AgentResult(output="never")

    text = "name: t\ntasks:\n  - {id: slow, input: x, timeout_s: 0.05, checks: [json_valid]}\n"
    records = await run_suite(parse_suite(text), Hangs())
    assert records[0].status == "error"
    assert records[0].result.error == "timed out after 0.05s"


async def test_latency_is_measured_when_adapter_does_not_report_it() -> None:
    records = await run_suite(parse_suite(many_tasks(1)), SlowAgent())
    latency = records[0].result.latency_ms
    assert latency is not None
    assert latency >= 10


async def test_adapter_reported_latency_is_kept() -> None:
    class Reports:
        async def run(self, task_input: AgentInput) -> AgentResult:
            return AgentResult(output="ok", latency_ms=1234.0)

    records = await run_suite(parse_suite(many_tasks(1)), Reports())
    assert records[0].result.latency_ms == 1234.0


async def test_exception_escaping_an_adapter_is_an_error_result() -> None:
    class Raises:
        async def run(self, task_input: AgentInput) -> AgentResult:
            raise RuntimeError("adapter bug")

    records = await run_suite(parse_suite(many_tasks(1)), Raises())
    assert records[0].status == "error"
    assert records[0].result.error == "RuntimeError: adapter bug"


class FlakyAgent:
    """Fails with an adapter error for the first ``failures`` calls."""

    def __init__(self, failures: int) -> None:
        self.calls = 0
        self.failures = failures

    async def run(self, task_input: AgentInput) -> AgentResult:
        self.calls += 1
        if self.calls <= self.failures:
            return AgentResult(error="503")
        return AgentResult(output="ok")


async def test_adapter_errors_are_retried_until_success() -> None:
    agent = FlakyAgent(failures=2)
    records = await run_suite(parse_suite(many_tasks(1)), agent, retries=2)
    assert records[0].status == "pass"
    assert records[0].tries == 3
    assert agent.calls == 3


async def test_retries_are_bounded() -> None:
    agent = FlakyAgent(failures=10)
    records = await run_suite(parse_suite(many_tasks(1)), agent, retries=2)
    assert records[0].status == "error"
    assert records[0].tries == 3
    assert agent.calls == 3


async def test_no_retries_by_default() -> None:
    agent = FlakyAgent(failures=1)
    records = await run_suite(parse_suite(many_tasks(1)), agent)
    assert records[0].tries == 1
    assert agent.calls == 1


async def test_failed_checks_are_never_retried() -> None:
    class Wrong:
        calls = 0

        async def run(self, task_input: AgentInput) -> AgentResult:
            self.calls += 1
            return AgentResult(output="wrong answer")

    agent = Wrong()
    records = await run_suite(parse_suite(many_tasks(1)), agent, retries=3)
    assert records[0].status == "fail"
    assert agent.calls == 1


async def test_retry_delay_backs_off_exponentially(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    real_sleep = asyncio.sleep

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        await real_sleep(0)

    monkeypatch.setattr("agent_evals.runner.asyncio.sleep", fake_sleep)
    await run_suite(
        parse_suite(many_tasks(1)), FlakyAgent(failures=3), retries=3, retry_delay_s=0.5
    )
    assert sleeps == [0.5, 1.0, 2.0]


async def test_negative_retries_rejected() -> None:
    with pytest.raises(ValueError, match="retries"):
        await run_suite(parse_suite(many_tasks(1)), SlowAgent(), retries=-1)


async def test_seed_is_offset_by_repeat_and_recorded() -> None:
    agent = ScriptedAgent()
    records = await run_suite(parse_suite(SUITE), agent, seed=100)
    assert [i.seed for i in agent.inputs] == [100, 101, 100]
    assert [r.seed for r in records] == [100, 101, 100]


async def test_no_seed_by_default() -> None:
    agent = ScriptedAgent()
    records = await run_suite(parse_suite(SUITE), agent)
    assert all(i.seed is None for i in agent.inputs)
    assert all(r.seed is None for r in records)


async def test_progress_callback_sees_every_attempt() -> None:
    seen: list[tuple[int, int, str]] = []
    await run_suite(
        parse_suite(SUITE),
        ScriptedAgent(),
        on_attempt=lambda done, total, record: seen.append((done, total, record.task_id)),
    )
    assert seen == [(1, 3, "greet"), (2, 3, "greet"), (3, 3, "lookup")]


async def test_spans_for_run_attempts_and_checks() -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))

    class Priced:
        async def run(self, task_input: AgentInput) -> AgentResult:
            return AgentResult(output="hello", usage=Usage(input_tokens=3, output_tokens=2))

    text = (
        "name: traced\ntasks:\n"
        "  - {id: a, input: x, checks: [{contains: hello}, {contains: zzz}]}\n"
    )
    await run_suite(parse_suite(text), Priced(), tracer=OtelTracer(provider.get_tracer("t")))

    spans = exporter.get_finished_spans()
    by_name: dict[str, list] = {}
    for span in spans:
        by_name.setdefault(span.name, []).append(span)
    assert len(by_name["agent_evals.run"]) == 1
    assert by_name["agent_evals.run"][0].attributes["suite"] == "traced"
    (attempt,) = by_name["agent_evals.task_attempt"]
    assert attempt.attributes["task_id"] == "a"
    assert attempt.attributes["passed"] is False
    assert attempt.attributes["status"] == "fail"
    assert attempt.attributes["input_tokens"] == 3
    assert attempt.attributes["output_tokens"] == 2
    assert "cost_usd" not in attempt.attributes
    assert [s.attributes["passed"] for s in by_name["agent_evals.check"]] == [True, False]
    assert {s.parent.span_id for s in by_name["agent_evals.check"]} == {attempt.context.span_id}
