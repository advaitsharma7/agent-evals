"""Agents used by adapter and runner tests."""

from agent_evals.models import AgentInput, AgentResult, ToolCall


def echo(task_input: AgentInput) -> str:
    return f"echo: {task_input.text}"


async def async_echo(task_input: AgentInput) -> AgentResult:
    return AgentResult(output=task_input.text.upper(), tool_calls=[ToolCall(name="t")])


def crash(task_input: AgentInput) -> str:
    raise ValueError("agent blew up")
