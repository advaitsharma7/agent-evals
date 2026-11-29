# OpenTelemetry tracing

Tracing is optional. Install the extra to use it:

```bash
pip install 'agent-evals[otel]'
```

Without the extra installed, tracing is a no-op and nothing is imported.

## Spans

| Span | Attributes |
|---|---|
| `agent_evals.run` | `suite`, `attempts` |
| `agent_evals.task_attempt` | `task_id`, `repeat`, `status`, `passed`, `latency_ms`, `tries`, `input_tokens`, `output_tokens`, `cost_usd` (the last three only when reported) |
| `agent_evals.check` | `check`, `task_id`, `status`, `passed`, `score` (when the check produces one) |

Check spans are children of their attempt span, and attempt spans of the run span.
Attributes without a value are omitted rather than set to null.

## Local debugging

```bash
agent-evals run suite.yaml --agent agent.yaml --trace
```

prints each finished span to stderr as one JSON line, using a private tracer provider
that does not touch your global OpenTelemetry configuration.

## From Python

`agent_evals.tracing.get_tracer()` returns a tracer backed by whatever provider your
application has configured (so spans go to your exporter), or a no-op tracer if
OpenTelemetry is not installed. Pass it to `run_suite` / `execute_run`:

```python
from agent_evals.runner import run_suite
from agent_evals.tracing import get_tracer

attempts = await run_suite(suite, agent, tracer=get_tracer())
```

The CLI's `run` command uses `get_tracer()` too, so running it under
`opentelemetry-instrument` with an exporter configured sends spans to that exporter
without `--trace`.
