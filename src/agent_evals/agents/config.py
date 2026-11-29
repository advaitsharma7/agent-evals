"""Agent configuration files and the factory that turns them into adapters."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, TypeAdapter, ValidationError

from agent_evals.agents.base import Agent
from agent_evals.agents.command import CommandAgent
from agent_evals.agents.http import HttpAgent
from agent_evals.agents.python import PythonAgent


class AgentConfigError(Exception):
    """An agent config file could not be loaded."""


class _Common(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    repo_path: str | None = None
    """Directory of the agent's git repository; its HEAD commit is recorded with runs."""

    _base_dir: Path | None = PrivateAttr(default=None)
    """Directory of the config file, for resolving relative paths (never serialized)."""

    def resolve(self, relative: str | None) -> Path | None:
        """``relative`` interpreted against the config file's directory."""
        if relative is None:
            return self._base_dir
        path = Path(relative)
        return path if path.is_absolute() or self._base_dir is None else self._base_dir / path


class PythonAgentConfig(_Common):
    type: Literal["python"]
    target: str


class HttpAgentConfig(_Common):
    type: Literal["http"]
    url: str
    request: dict[str, Any] = Field(default_factory=lambda: {"input": "$input"})
    response: dict[str, str] = Field(default_factory=lambda: {"output": "output"})
    headers: dict[str, str] = Field(default_factory=dict)
    timeout_s: float = Field(default=30.0, gt=0)


class CommandAgentConfig(_Common):
    type: Literal["command"]
    command: str | list[str]
    timeout_s: float = Field(default=60.0, gt=0)
    cwd: str | None = None
    """Working directory for the command, relative to the config file (default: its folder)."""


AgentConfig = Annotated[
    PythonAgentConfig | HttpAgentConfig | CommandAgentConfig, Field(discriminator="type")
]


def parse_agent_config(data: Any, source: str = "<string>") -> AgentConfig:
    try:
        return TypeAdapter(AgentConfig).validate_python(data)
    except ValidationError as exc:
        lines = [f"{source}: invalid agent config"]
        for error in exc.errors():
            where = ".".join(str(p) for p in error["loc"][1:]) or "<root>"
            lines.append(f"  - {where}: {error['msg']}")
        raise AgentConfigError("\n".join(lines)) from exc


def load_agent_config(path: str | Path) -> AgentConfig:
    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise AgentConfigError(f"cannot read agent config {path}: {exc.strerror}") from exc
    except yaml.YAMLError as exc:
        raise AgentConfigError(f"{path}: invalid YAML: {exc}") from exc
    config = parse_agent_config(data, source=str(path))
    config._base_dir = path.resolve().parent
    return config


def build_agent(config: AgentConfig) -> Agent:
    """Instantiate the adapter described by ``config``."""
    if isinstance(config, PythonAgentConfig):
        return PythonAgent.from_path(config.target)
    if isinstance(config, HttpAgentConfig):
        return HttpAgent(
            config.url, config.request, config.response, config.headers, config.timeout_s
        )
    return CommandAgent(config.command, config.timeout_s, cwd=config.resolve(config.cwd))
