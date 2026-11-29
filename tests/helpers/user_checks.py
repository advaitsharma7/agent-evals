"""Functions used as ``python`` checks and adapters in tests."""

from agent_evals.models import AgentResult, Task


def non_empty(result: AgentResult, task: Task) -> bool:
    return bool(result.output.strip())


def length_at_most(result: AgentResult, task: Task, limit: int) -> tuple[bool, str]:
    n = len(result.output)
    return n <= limit, f"{n} chars (limit {limit})"


async def async_ok(result: AgentResult, task: Task) -> bool:
    return True


def returns_garbage(result: AgentResult, task: Task) -> str:
    return "yes"


def explodes(result: AgentResult, task: Task) -> bool:
    raise RuntimeError("user code bug")
