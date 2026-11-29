"""Load and validate suite files written in YAML."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from agent_evals.models import Suite


class SuiteError(Exception):
    """A suite file could not be loaded. The message says where and why."""


def normalize_check(raw: Any) -> Any:
    """Expand the shorthand forms of a check into ``{"type": ..., "params": {...}}``.

    Accepted forms::

        - json_valid                      # bare name, no parameters
        - contains: refund                # name: scalar -> {"value": scalar}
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
        return {"type": name, "params": value if isinstance(value, dict) else {"value": value}}
    return raw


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
    return Suite.model_validate(data)


def load_suite(path: str | Path) -> Suite:
    """Read a suite from a YAML file."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SuiteError(f"cannot read suite file {path}: {exc.strerror}") from exc
    return parse_suite(text, source=str(path))
