"""Core data models shared by the loader, adapters, runner and storage."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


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
