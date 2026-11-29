"""Checks that look at the agent's text output."""

from __future__ import annotations

import re
import string
from typing import Any, Literal

from pydantic import field_validator

from agent_evals.checks.base import (
    CheckContext,
    CheckResult,
    StrictParams,
    failed,
    passed,
    register,
)


def _as_list(value: str | list[str]) -> list[str]:
    return [value] if isinstance(value, str) else value


class ContainsParams(StrictParams):
    value: str | list[str]
    case_sensitive: bool = True


@register("contains", ContainsParams)
def contains(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when every given substring appears in the output."""
    output = ctx.result.output
    haystack = output if params.case_sensitive else output.lower()
    missing = [
        needle
        for needle in _as_list(params.value)
        if (needle if params.case_sensitive else needle.lower()) not in haystack
    ]
    if missing:
        return failed(f"output is missing {', '.join(repr(m) for m in missing)}")
    return passed("all expected text present")


@register("not_contains", ContainsParams)
def not_contains(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when none of the given substrings appear in the output."""
    output = ctx.result.output
    haystack = output if params.case_sensitive else output.lower()
    found = [
        needle
        for needle in _as_list(params.value)
        if (needle if params.case_sensitive else needle.lower()) in haystack
    ]
    if found:
        return failed(f"output contains forbidden text {', '.join(repr(f) for f in found)}")
    return passed("no forbidden text present")


_PUNCTUATION = str.maketrans("", "", string.punctuation)
_FLAGS = {"i": re.IGNORECASE, "m": re.MULTILINE, "s": re.DOTALL}


class RegexParams(StrictParams):
    pattern: str
    flags: list[Literal["i", "m", "s"]] = []

    @field_validator("pattern")
    @classmethod
    def _compiles(cls, value: str) -> str:
        try:
            re.compile(value)
        except re.error as exc:
            raise ValueError(f"invalid regular expression: {exc}") from exc
        return value


@register("regex", RegexParams, scalar_param="pattern")
def regex(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when the pattern matches anywhere in the output (``re.search``)."""
    flags = 0
    for flag in params.flags:
        flags |= _FLAGS[flag]
    if re.search(params.pattern, ctx.result.output, flags):
        return passed(f"matched /{params.pattern}/")
    return failed(f"output does not match /{params.pattern}/")


Normalizer = Literal["strip", "lower", "collapse_whitespace", "strip_punctuation"]


class EqualsParams(StrictParams):
    value: str
    normalize: list[Normalizer] = ["strip"]


def _normalize(text: str, steps: list[Normalizer]) -> str:
    for step in steps:
        if step == "strip":
            text = text.strip()
        elif step == "lower":
            text = text.lower()
        elif step == "collapse_whitespace":
            text = " ".join(text.split())
        else:
            text = text.translate(_PUNCTUATION)
    return text


@register("equals", EqualsParams)
def equals(ctx: CheckContext, params: Any) -> CheckResult:
    """Pass when the output equals the expected text after the chosen normalization."""
    actual = _normalize(ctx.result.output, params.normalize)
    expected = _normalize(params.value, params.normalize)
    if actual == expected:
        return passed("output equals expected text")
    return failed(f"expected {expected!r} but got {actual!r}")
