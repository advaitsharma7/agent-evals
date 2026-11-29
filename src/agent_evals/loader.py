"""Load and validate suite files written in YAML."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from agent_evals.checks import CheckConfigError, scalar_param_for, validate_spec
from agent_evals.models import Suite


class SuiteError(Exception):
    """A suite file could not be loaded. The message says where and why."""


def normalize_check(raw: Any) -> Any:
    """Expand the shorthand forms of a check into ``{"type": ..., "params": {...}}``.

    Accepted forms::

        - json_valid                      # bare name, no parameters
        - contains: refund                # name: scalar -> the check's main parameter
        - tool_called: {name: lookup}     # name: mapping -> parameters
        - {type: regex, pattern: "^ok"}   # explicit type, remaining keys are parameters
    """
    if isinstance(raw, str):
        return {"type": raw, "params": {}}
    if not isinstance(raw, dict):
        return raw
    if "type" in raw:
        params = {key: value for key, value in raw.items() if key != "type"}
        return {"type": raw["type"], "params": params}
    if len(raw) == 1:
        ((name, value),) = raw.items()
        if isinstance(value, dict):
            return {"type": name, "params": value}
        return {"type": name, "params": {scalar_param_for(name): value}}
    return raw


def _location(loc: tuple[int | str, ...], data: Any) -> str:
    """Render a pydantic error location like ``tasks[2] (id=refund).checks[0]``."""
    rendered = ""
    node = data
    for part in loc:
        if isinstance(part, int):
            rendered += f"[{part}]"
            node = node[part] if isinstance(node, list) and part < len(node) else None
            if isinstance(node, dict) and "id" in node and rendered.startswith("tasks"):
                rendered += f" (id={node['id']})"
        else:
            rendered += f".{part}" if rendered else str(part)
            node = node.get(part) if isinstance(node, dict) else None
    return rendered or "<root>"


def _format_validation_error(exc: ValidationError, data: Any, source: str) -> str:
    lines = [f"{source}: invalid suite ({exc.error_count()} problem(s))"]
    for error in exc.errors():
        lines.append(f"  - {_location(error['loc'], data)}: {error['msg']}")
    return "\n".join(lines)


def parse_suite(text: str, source: str = "<string>") -> Suite:
    """Parse suite YAML text into a :class:`Suite`."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise SuiteError(f"{source}: invalid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise SuiteError(f"{source}: expected a mapping at the top level")
    for task in data.get("tasks") or []:
        if isinstance(task, dict) and isinstance(task.get("checks"), list):
            task["checks"] = [normalize_check(check) for check in task["checks"]]
    try:
        suite = Suite.model_validate(data)
    except ValidationError as exc:
        raise SuiteError(_format_validation_error(exc, data, source)) from exc
    problems = []
    for index, task in enumerate(suite.tasks):
        for check_index, spec in enumerate(task.checks):
            try:
                validate_spec(spec)
            except CheckConfigError as exc:
                where = f"tasks[{index}] (id={task.id}).checks[{check_index}]"
                problems.append(f"  - {where}: {exc}")
    if problems:
        header = f"{source}: invalid suite ({len(problems)} problem(s))"
        raise SuiteError("\n".join([header, *problems]))
    return suite


def load_suite(path: str | Path) -> Suite:
    """Read a suite from a YAML file."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SuiteError(f"cannot read suite file {path}: {exc.strerror}") from exc
    return parse_suite(text, source=str(path))
