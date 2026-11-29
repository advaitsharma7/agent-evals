"""Resolve ``module:attr`` / ``module.attr`` references to Python objects."""

from __future__ import annotations

import importlib
from typing import Any


class ImportPathError(ImportError):
    """A dotted path could not be resolved to an object."""


def import_object(path: str) -> Any:
    """Import the object named by ``package.module:attr`` or ``package.module.attr``."""
    if ":" in path:
        module_name, _, attr = path.partition(":")
    else:
        module_name, _, attr = path.rpartition(".")
    if not module_name or not attr:
        raise ImportPathError(f"{path!r} is not a 'module:attribute' path")
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        raise ImportPathError(f"cannot import module {module_name!r}: {exc}") from exc
    obj: Any = module
    for part in attr.split("."):
        try:
            obj = getattr(obj, part)
        except AttributeError:
            raise ImportPathError(f"module {module_name!r} has no attribute {attr!r}") from None
    return obj
