"""JSONPath-lite: dotted keys with integer list indexes, e.g. ``choices.0.message.content``."""

from __future__ import annotations

from typing import Any

_MISSING = object()


def lookup(data: Any, path: str, default: Any = None) -> Any:
    """Return the value at ``path`` inside nested dicts/lists, or ``default`` if absent."""
    node = data
    for part in path.split("."):
        if isinstance(node, dict):
            node = node.get(part, _MISSING)
        elif isinstance(node, list):
            try:
                node = node[int(part)]
            except (ValueError, IndexError):
                return default
        else:
            return default
        if node is _MISSING:
            return default
    return node
