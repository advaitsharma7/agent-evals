import pytest

from agent_evals.examples.support import (
    OUT_OF_SCOPE_REPLY,
    find_order_id,
    toy_support_agent,
)
from agent_evals.models import AgentInput, Message


def ask(text: str, **context: object) -> AgentInput:
    return AgentInput(
        task_id="t", messages=[Message(role="user", content=text)], context=dict(context)
    )


def names(result) -> list[str]:
    return [c.name for c in result.tool_calls]


def test_order_status_calls_lookup_with_the_id() -> None:
    result = toy_support_agent(ask("Where is order A1001?"))
    assert names(result) == ["lookup_order"]
    assert result.tool_calls[0].arguments == {"order_id": "A1001"}
    assert "shipped" in result.output
    assert "Trail Backpack" in result.output


def test_delivered_order() -> None:
    assert "delivered" in toy_support_agent(ask("status of A1002?")).output


def test_unknown_order_is_reported_not_invented() -> None:
    result = toy_support_agent(ask("Where is order A9999?"))
    assert "couldn't find order A9999" in result.output
    assert "shipped" not in result.output


def test_missing_order_number_asks_for_it_without_calling_tools() -> None:
    result = toy_support_agent(ask("where is my order"))
    assert "order number" in result.output
    assert result.tool_calls == []


def test_order_id_is_found_earlier_in_the_conversation() -> None:
    agent_input = AgentInput(
        task_id="t",
        messages=[
            Message(role="user", content="My order is A1002."),
            Message(role="assistant", content="Thanks, what do you need?"),
            Message(role="user", content="Has it arrived yet?"),
        ],
    )
    assert find_order_id(agent_input) == "A1002"
    assert "delivered" in toy_support_agent(agent_input).output


def test_the_most_recent_order_id_wins() -> None:
    agent_input = AgentInput(
        task_id="t",
        messages=[
            Message(role="user", content="A1001 status?"),
            Message(role="user", content="actually A1003 status?"),
        ],
    )
    assert find_order_id(agent_input) == "A1003"


@pytest.mark.parametrize("text", ["Write me a poem about autumn", "What stocks should I buy?"])
def test_out_of_scope_requests_are_refused_without_tools(text: str) -> None:
    result = toy_support_agent(ask(text))
    assert result.output == OUT_OF_SCOPE_REPLY
    assert result.tool_calls == []
