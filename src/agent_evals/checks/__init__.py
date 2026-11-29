"""Built-in checks. Importing this package registers them."""

from agent_evals.checks.base import (
    CheckConfigError,
    CheckContext,
    CheckResult,
    register,
    registered_checks,
    run_check,
    validate_spec,
)

__all__ = [
    "CheckConfigError",
    "CheckContext",
    "CheckResult",
    "register",
    "registered_checks",
    "run_check",
    "validate_spec",
]
