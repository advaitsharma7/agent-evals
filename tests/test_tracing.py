import io
import json
import sys

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from agent_evals.tracing import (
    NoopTracer,
    OtelTracer,
    TracingUnavailableError,
    console_tracer,
    get_tracer,
)


def test_noop_tracer_accepts_everything() -> None:
    with NoopTracer().span("x", a=1) as span:
        span.set("k", "v")


def test_get_tracer_without_opentelemetry_is_noop(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "opentelemetry", None)
    assert isinstance(get_tracer(), NoopTracer)


def test_get_tracer_with_opentelemetry_is_otel() -> None:
    assert isinstance(get_tracer(), OtelTracer)


def test_otel_tracer_records_nested_spans_with_attributes() -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = OtelTracer(provider.get_tracer("test"))

    with tracer.span("outer", suite="s") as outer:
        outer.set("passed", True)
        with tracer.span("inner") as inner:
            inner.set("skipped", None)

    spans = {s.name: s for s in exporter.get_finished_spans()}
    assert spans["outer"].attributes == {"suite": "s", "passed": True}
    assert spans["inner"].attributes == {}
    assert spans["inner"].parent is not None
    assert spans["inner"].parent.span_id == spans["outer"].context.span_id


def test_console_tracer_writes_one_json_line_per_span() -> None:
    buffer = io.StringIO()
    tracer = console_tracer(buffer)
    with tracer.span("outer", suite="s"), tracer.span("inner"):
        pass
    lines = [json.loads(line) for line in buffer.getvalue().splitlines()]
    assert [line["name"] for line in lines] == ["inner", "outer"]
    assert lines[1]["attributes"] == {"suite": "s"}


def test_console_tracer_explains_missing_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "opentelemetry.sdk.trace", None)
    with pytest.raises(TracingUnavailableError, match=r"agent-evals\[otel\]"):
        console_tracer()
