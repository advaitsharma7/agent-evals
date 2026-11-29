"""Core data models shared by the loader, adapters, runner and storage."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Message(BaseModel):
    """One chat message in a task input."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant", "tool"]
    content: str


class ToolCall(BaseModel):
    """A tool invocation an agent made while solving a task."""

    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class Usage(BaseModel):
    """Token and cost accounting, as reported by the agent adapter."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None

    @property
    def total_tokens(self) -> int | None:
        if self.input_tokens is None and self.output_tokens is None:
            return None
        return (self.input_tokens or 0) + (self.output_tokens or 0)


class AgentResult(BaseModel):
    """Everything an agent returned for one attempt at a task."""

    output: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    usage: Usage | None = None
    latency_ms: float | None = None
    raw: Any = None
    error: str | None = None


class AgentInput(BaseModel):
    """What an agent adapter receives for one attempt."""

    task_id: str
    messages: list[Message]
    context: dict[str, Any] = Field(default_factory=dict)
    seed: int | None = None
    attempt: int = 0

    @property
    def text(self) -> str:
        """Content of the last user message (empty string if there is none)."""
        for message in reversed(self.messages):
            if message.role == "user":
                return message.content
        return ""


class CheckSpec(BaseModel):
    """A check as written in a suite: its registered type plus raw parameters."""

    model_config = ConfigDict(extra="forbid")

    type: str
    params: dict[str, Any] = Field(default_factory=dict)


class Task(BaseModel):
    """One unit of work for the agent, with the checks that score it."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    input: str | list[Message]
    context: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    checks: list[CheckSpec] = Field(min_length=1)
    repeats: int | None = Field(default=None, ge=1)
    timeout_s: float | None = Field(default=None, gt=0)

    def messages(self) -> list[Message]:
        """The task input as a list of chat messages."""
        if isinstance(self.input, str):
            return [Message(role="user", content=self.input)]
        return list(self.input)


class SuiteDefaults(BaseModel):
    """Suite-wide values that tasks may override."""

    model_config = ConfigDict(extra="forbid")

    repeats: int = Field(default=1, ge=1)
    timeout_s: float = Field(default=60.0, gt=0)


class Suite(BaseModel):
    """A named collection of tasks."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    description: str = ""
    defaults: SuiteDefaults = Field(default_factory=SuiteDefaults)
    tasks: list[Task] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_task_ids(self) -> Suite:
        seen: set[str] = set()
        for task in self.tasks:
            if task.id in seen:
                raise ValueError(f"duplicate task id {task.id!r}")
            seen.add(task.id)
        return self

    def repeats_for(self, task: Task) -> int:
        return task.repeats if task.repeats is not None else self.defaults.repeats

    def timeout_for(self, task: Task) -> float:
        return task.timeout_s if task.timeout_s is not None else self.defaults.timeout_s

    def select(self, tags: list[str] | None = None, task_ids: list[str] | None = None) -> Suite:
        """A copy keeping only tasks with any of ``tags`` and/or an id in ``task_ids``.

        When both filters are given a task must satisfy both. Raises ``ValueError`` if
        nothing is left, or if a requested id does not exist.
        """
        known = {task.id for task in self.tasks}
        missing = [task_id for task_id in task_ids or [] if task_id not in known]
        if missing:
            raise ValueError(f"unknown task id(s): {', '.join(missing)}")
        kept = [
            task
            for task in self.tasks
            if (not tags or set(tags) & set(task.tags)) and (not task_ids or task.id in task_ids)
        ]
        if not kept:
            raise ValueError("no tasks match the given filters")
        return self.model_copy(update={"tasks": kept})

    def with_overrides(self, repeats: int | None = None, timeout_s: float | None = None) -> Suite:
        """A copy where every task uses ``repeats`` / ``timeout_s`` regardless of its own."""
        tasks = [
            task.model_copy(
                update={
                    "repeats": repeats if repeats is not None else task.repeats,
                    "timeout_s": timeout_s if timeout_s is not None else task.timeout_s,
                }
            )
            for task in self.tasks
        ]
        return self.model_copy(update={"tasks": tasks})
