"""Checks for structured (JSON) output."""

from __future__ import annotations

import json
import re
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from pydantic import Field, field_validator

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


class JsonSchemaParams(StrictParams):
    schema_: dict[str, Any] = Field(alias="schema")
    strip_code_fence: bool = True

    @field_validator("schema_")
    @classmethod
    def _is_valid_schema(cls, value: dict[str, Any]) -> dict[str, Any]:
        try:
            Draft202012Validator.check_schema(value)
        except SchemaError as exc:
            raise ValueError(f"invalid JSON Schema: {exc.message}") from exc
        return value


@register("json_schema", JsonSchemaParams)
def json_schema(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when the output is JSON that validates against the given JSON Schema."""
    try:
        document = parse_json_output(ctx.result.output, params.strip_code_fence)
    except json.JSONDecodeError as exc:
        return failed(f"output is not valid JSON: {exc.msg}")
    validator = Draft202012Validator(params.schema_)
    errors = sorted(validator.iter_errors(document), key=lambda e: list(e.absolute_path))
    if not errors:
        return passed("output matches schema")
    shown = "; ".join(
        f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}" for e in errors[:3]
    )
    more = f" (+{len(errors) - 3} more)" if len(errors) > 3 else ""
    return failed(f"schema violations: {shown}{more}")
