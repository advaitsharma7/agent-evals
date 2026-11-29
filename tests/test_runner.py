from agent_evals.loader import parse_suite
from agent_evals.models import AgentInput, AgentResult, ToolCall
from agent_evals.runner import run_suite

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
