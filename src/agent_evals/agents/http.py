"""Adapter that POSTs a task to an HTTP endpoint."""

from __future__ import annotations

import os
import re
from typing import Any

import httpx

from agent_evals.dotted import lookup
from agent_evals.models import AgentInput, AgentResult, ToolCall, Usage

_ENV_REF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def expand_env(value: str) -> str:
    """Replace ``${NAME}`` with the environment variable's value (error if unset)."""

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in os.environ:
            raise KeyError(f"environment variable {name} is not set")
        return os.environ[name]

    return _ENV_REF.sub(replace, value)


def render_template(template: Any, values: dict[str, Any]) -> Any:
    """Fill ``$name`` placeholders in a JSON-like template.

    A string that is exactly ``$name`` is replaced by the value itself (keeping its
    type: list, dict, int). Other strings and non-string leaves are kept as written.
    """
    if isinstance(template, str) and template.startswith("$") and template[1:] in values:
        return values[template[1:]]
    if isinstance(template, dict):
        return {key: render_template(value, values) for key, value in template.items()}
    if isinstance(template, list):
        return [render_template(item, values) for item in template]
    return template


def request_values(task_input: AgentInput) -> dict[str, Any]:
    """Names available as ``$placeholders`` in an HTTP request template."""
    return {
        "input": task_input.text,
        "messages": [m.model_dump() for m in task_input.messages],
        "context": task_input.context,
        "task_id": task_input.task_id,
        "seed": task_input.seed,
        "attempt": task_input.attempt,
    }


def map_response(body: Any, mapping: dict[str, str]) -> AgentResult:
    """Build an :class:`AgentResult` from a JSON body using dotted-key ``mapping``.

    Recognized keys: ``output``, ``tool_calls`` (list of ``{name, arguments}``),
    ``input_tokens``, ``output_tokens``, ``cost_usd``.
    """
    output = lookup(body, mapping["output"]) if "output" in mapping else None
    raw_calls = lookup(body, mapping["tool_calls"], []) if "tool_calls" in mapping else []
    calls = [
        ToolCall(name=str(c["name"]), arguments=c.get("arguments") or {})
        for c in raw_calls or []
        if isinstance(c, dict) and "name" in c
    ]
    usage = Usage(
        input_tokens=lookup(body, mapping["input_tokens"]) if "input_tokens" in mapping else None,
        output_tokens=lookup(body, mapping["output_tokens"])
        if "output_tokens" in mapping
        else None,
        cost_usd=lookup(body, mapping["cost_usd"]) if "cost_usd" in mapping else None,
    )
    has_usage = any(v is not None for v in usage.model_dump().values())
    return AgentResult(
        output="" if output is None else str(output),
        tool_calls=calls,
        usage=usage if has_usage else None,
        raw=body,
    )


class HttpAgent:
    """POST a templated JSON body and map the JSON response onto an AgentResult."""

    def __init__(
        self,
        url: str,
        request: dict[str, Any],
        response: dict[str, str],
        headers: dict[str, str] | None = None,
        timeout_s: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._url = url
        self._request = request
        self._response = response
        self._headers = headers or {}
        self._timeout_s = timeout_s
        self._client = client

    async def run(self, task_input: AgentInput) -> AgentResult:
        try:
            headers = {k: expand_env(v) for k, v in self._headers.items()}
            body = render_template(self._request, request_values(task_input))
            client = self._client or httpx.AsyncClient()
            try:
                reply = await client.post(
                    self._url, json=body, headers=headers, timeout=self._timeout_s
                )
            finally:
                if self._client is None:
                    await client.aclose()
            reply.raise_for_status()
            return map_response(reply.json(), self._response)
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            return AgentResult(error=f"HTTP {code} from {self._url}: {exc.response.text[:200]}")
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            return AgentResult(error=f"{type(exc).__name__}: {exc}")
