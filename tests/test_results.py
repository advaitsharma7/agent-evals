from agent_evals.checks.base import CheckResult
from agent_evals.models import AgentResult
from agent_evals.results import derive_status


def check(status: str) -> CheckResult:
    return CheckResult(check="c", status=status)  # type: ignore[arg-type]


def test_all_passing_is_pass() -> None:
    assert derive_status(AgentResult(), [check("pass"), check("pass")]) == "pass"


def test_any_failing_check_is_fail() -> None:
    assert derive_status(AgentResult(), [check("pass"), check("fail")]) == "fail"


def test_unevaluable_check_is_error_when_nothing_failed() -> None:
    assert derive_status(AgentResult(), [check("pass"), check("error")]) == "error"


def test_fail_outranks_check_error() -> None:
    assert derive_status(AgentResult(), [check("error"), check("fail")]) == "fail"


def test_adapter_error_is_error_regardless_of_checks() -> None:
    assert derive_status(AgentResult(error="boom"), [check("pass")]) == "error"
