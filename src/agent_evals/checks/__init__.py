"""Built-in checks. Importing this package registers them."""

from agent_evals.checks import custom as _custom  # noqa: F401
from agent_evals.checks import judged as _judged  # noqa: F401
from agent_evals.checks import limits as _limits  # noqa: F401
from agent_evals.checks import structured as _structured  # noqa: F401  (registers checks)
from agent_evals.checks import text as _text  # noqa: F401
from agent_evals.checks import tools as _tools  # noqa: F401
from agent_evals.checks.base import (
    CheckConfigError,
    CheckContext,
    CheckResult,
    register,
    registered_checks,
    run_check,
    scalar_param_for,
    validate_spec,
)

__all__ = [
    "CheckConfigError",
    "CheckContext",
    "CheckResult",
    "register",
    "registered_checks",
    "run_check",
    "scalar_param_for",
    "validate_spec",
]
