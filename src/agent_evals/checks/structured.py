"""Checks for structured (JSON) output."""

from __future__ import annotations

import json
import re
from typing import Any

from agent_evals.checks.base import (
    CheckContext,
    CheckResult,
    StrictParams,
    failed,
    passed,
    register,
)

_FENCE = re.compile(r"^```[a-zA-Z0-9_-]*\s*\n(.*?)\n?```\s*$", re.DOTALL)


def parse_json_output(output: str, strip_code_fence: bool = True) -> Any:
    """Parse ``output`` as JSON, optionally unwrapping a single Markdown code fence."""
    text = output.strip()
    if strip_code_fence:
        match = _FENCE.match(text)
        if match:
            text = match.group(1)
    return json.loads(text)


class JsonValidParams(StrictParams):
    strip_code_fence: bool = True


@register("json_valid", JsonValidParams)
def json_valid(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when the whole output parses as JSON."""
    try:
        parse_json_output(ctx.result.output, params.strip_code_fence)
    except json.JSONDecodeError as exc:
        return failed(f"output is not valid JSON: {exc.msg} (line {exc.lineno}, col {exc.colno})")
    return passed("output is valid JSON")
