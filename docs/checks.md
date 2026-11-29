# Checks

A check inspects one attempt's result and returns `pass`, `fail` or `error`, a reason
and optionally a 0-1 score. A task passes when none of its checks fail. `error` means
the check could not be evaluated (bad configuration, no judge, a judge outage, a user
function that raised); it is reported separately and never counted as a failure of
the agent.

| Check | Parameters | Passes when |
|---|---|---|
| `contains` | `value` (string or list), `case_sensitive` (true) | every given substring is in the output |
| `not_contains` | `value`, `case_sensitive` | none of the substrings is in the output |
| `regex` | `pattern`, `flags` (`i`, `m`, `s`) | the pattern matches anywhere (`re.search`) |
| `equals` | `value`, `normalize` (`strip` default; `lower`, `collapse_whitespace`, `strip_punctuation`) | output equals `value` after normalization |
| `json_valid` | `strip_code_fence` (true) | the whole output parses as JSON |
| `json_schema` | `schema` (inline JSON Schema), `strip_code_fence` | output is JSON valid against the schema |
| `tool_called` | `name`, `arguments` (subset match), `min_times` (1) | the tool was called, with matching arguments, at least `min_times` |
| `tool_not_called` | `name` | the tool was never called |
| `max_tool_calls` | `value` | the agent made at most `value` tool calls |
| `max_latency_ms` | `value` | the attempt took at most `value` ms |
| `max_tokens` | `value` | input + output tokens at most `value` |
| `max_cost_usd` | `value` | reported cost at most `value` |
| `llm_judge` | `rubric`, `threshold` (0.7) | the judge's score reaches the threshold |
| `python` | `path`, `args` | your function returns true |

## Details worth knowing

- **Argument matching** in `tool_called` is a recursive subset: every key you list must
  be present with an equal value; extra keys in the agent's call are ignored. Lists
  must match element for element.
- **Usage checks** (`max_tokens`, `max_cost_usd`) need the adapter to report usage. If
  it did not, the check is an `error`, not a silent pass. `max_latency_ms` uses the
  adapter's latency, or the runner's own measurement.
- **`json_schema`** uses JSON Schema draft 2020-12. A schema that is itself invalid is
  an `error`.
- **`regex`** validates the pattern when the suite loads.

## Writing your own

A `python` check names a function as `package.module:function` (or
`package.module.function`). It receives the `AgentResult` and the `Task`, plus any
`args` you configure, and may be sync or async:

```python
def polite(result, task, max_exclamations=1):
    count = result.output.count("!")
    return count <= max_exclamations, f"{count} exclamation marks"
```

```yaml
checks:
  - python: {path: my_checks:polite, args: {max_exclamations: 2}}
```

Return a `bool`, a `(bool, reason)` tuple, or a `CheckResult`. Anything else, or an
exception, becomes an `error` with the message.

To add a built-in check, define a parameter model and register a function:

```python
from agent_evals.checks import register
from agent_evals.checks.base import StrictParams, failed, passed


class MaxWordsParams(StrictParams):
    value: int


@register("max_words", MaxWordsParams)
def max_words(ctx, params):
    n = len(ctx.result.output.split())
    return passed() if n <= params.value else failed(f"{n} words")
```
