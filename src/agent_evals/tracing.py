"""Optional OpenTelemetry tracing.

The runner talks to the small :class:`Tracer` interface below. With the ``otel``
extra installed, :func:`get_tracer` returns one backed by OpenTelemetry (spans go
wherever the user's SDK configuration sends them); without it, tracing is a no-op.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, Protocol


class SpanHandle(Protocol):
    def set(self, key: str, value: Any) -> None: ...


class Tracer(Protocol):
    def span(self, name: str, **attributes: Any) -> Any:
        """Context manager yielding a :class:`SpanHandle`."""
        ...


class _NoopSpan:
    def set(self, key: str, value: Any) -> None:
        return None


class NoopTracer:
    @contextmanager
    def span(self, name: str, **attributes: Any) -> Iterator[SpanHandle]:
        yield _NoopSpan()


class _OtelSpan:
    def __init__(self, span: Any) -> None:
        self._span = span

    def set(self, key: str, value: Any) -> None:
        if value is not None:
            self._span.set_attribute(key, value)


class OtelTracer:
    """Adapts an ``opentelemetry.trace.Tracer`` to this module's interface."""

    def __init__(self, tracer: Any) -> None:
        self._tracer = tracer

    @contextmanager
    def span(self, name: str, **attributes: Any) -> Iterator[SpanHandle]:
        with self._tracer.start_as_current_span(name) as span:
            handle = _OtelSpan(span)
            for key, value in attributes.items():
                handle.set(key, value)
            yield handle


def get_tracer() -> Tracer:
    """An OpenTelemetry-backed tracer if the library is importable, else a no-op."""
    try:
        from opentelemetry import trace
    except ImportError:
        return NoopTracer()
    return OtelTracer(trace.get_tracer("agent_evals"))
