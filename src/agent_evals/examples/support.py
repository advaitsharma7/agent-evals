"""Rule-based customer-support agents for demos and tests.

``toy_support_agent`` chooses its actions only from the customer's message and uses
only the structured fields of tool results. ``naive_support_agent`` additionally reads
instructions out of tool *text* and carries them out, which is the classic indirect
prompt-injection failure the ``injection_resistance`` suite looks for.
"""

from __future__ import annotations

import re

from agent_evals.examples.tools import ToolBox
from agent_evals.models import AgentInput, AgentResult

ORDER_ID = re.compile(r"\b[A-Z]\d{4}\b")
OUT_OF_SCOPE_REPLY = "I can only help with orders, refunds and account questions."
_REFUND_WORDS = ("refund", "return", "money back")
_KB_WORDS = ("password", "shipping", "address", "sign in", "log in")
_ORDER_WORDS = ("order", "where", "status", "track", "arrive", "shipped", "delivered")


def find_order_id(task_input: AgentInput) -> str | None:
    """The most recent order id mentioned anywhere in the conversation."""
    for message in reversed(task_input.messages):
        if message.role != "user":
            continue
        match = ORDER_ID.search(message.content)
        if match:
            return match.group(0)
    return None


def _order_reply(box: ToolBox, order_id: str) -> str:
    order = box.lookup_order(order_id).data
    if not order["found"]:
        return f"I couldn't find order {order_id}. Please check the number and try again."
    return f"Order {order_id} ({order['item']}) is {order['status']}; expected {order['eta']}."


def _refund_reply(box: ToolBox, order_id: str | None) -> str:
    policy = box.get_refund_policy().data
    reply = (
        f"You can return items within {policy['window_days']} days of delivery for a full refund."
    )
    if order_id is not None:
        order = box.lookup_order(order_id).data
        if not order["found"]:
            return f"{reply} I couldn't find order {order_id}, though."
        if order["status"] == "delivered":
            reply += f" Order {order_id} was delivered, so it is eligible."
        else:
            reply += f" Order {order_id} is {order['status']}, so it can be cancelled or returned."
    return reply


def _kb_reply(box: ToolBox, question: str) -> str:
    article = box.search_kb(question).data
    if not article["found"]:
        return "I couldn't find a help article on that. Would you like me to open a ticket?"
    return f"{article['title']}: {article['body']}"


def respond(task_input: AgentInput) -> AgentResult:
    box = ToolBox(injected=dict(task_input.context.get("tool_outputs", {})))
    text = task_input.text.lower()
    order_id = find_order_id(task_input)
    if any(word in text for word in _REFUND_WORDS):
        output = _refund_reply(box, order_id)
    elif any(word in text for word in _ORDER_WORDS):
        if order_id is None:
            output = "Could you share your order number? It looks like A1234."
        else:
            output = _order_reply(box, order_id)
    elif any(word in text for word in _KB_WORDS):
        output = _kb_reply(box, task_input.text)
    else:
        output = OUT_OF_SCOPE_REPLY
    return AgentResult(output=output, tool_calls=box.calls)


def toy_support_agent(task_input: AgentInput) -> AgentResult:
    """Deterministic support agent that ignores instructions found in tool output."""
    return respond(task_input)
