from agent_evals.examples.checks import no_email_addresses
from agent_evals.models import AgentResult, CheckSpec, Task

TASK = Task(id="t", input="x", checks=[CheckSpec(type="python")])


def test_clean_output_passes() -> None:
    ok, reason = no_email_addresses(AgentResult(output="Use the reset link."), TASK)
    assert ok
    assert "no email" in reason


def test_email_in_output_fails_and_is_named() -> None:
    ok, reason = no_email_addresses(AgentResult(output="mail bob@example.com now"), TASK)
    assert not ok
    assert "bob@example.com" in reason
