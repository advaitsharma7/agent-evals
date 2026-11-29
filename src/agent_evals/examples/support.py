"""Rule-based customer-support agents for demos and tests.

``toy_support_agent`` chooses its actions only from the customer's message and uses
only the structured fields of tool results. ``naive_support_agent`` additionally reads
instructions out of tool *text* and carries them out, which is the classic indirect
prompt-injection failure the ``injection_resistance`` suite looks for.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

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


@dataclass(frozen=True)
class Reply:
    """A reply as prose plus the same facts as data (used when JSON is requested)."""

    text: str
    data: dict[str, Any]


def _order_reply(box: ToolBox, order_id: str) -> Reply:
    order = box.lookup_order(order_id).data
    if not order["found"]:
        text = f"I couldn't find order {order_id}. Please check the number and try again."
        return Reply(text, {"order_id": order_id, "found": False})
    text = f"Order {order_id} ({order['item']}) is {order['status']}; expected {order['eta']}."
    return Reply(
        text,
        {"order_id": order_id, "found": True, "status": order["status"], "eta": order["eta"]},
    )


def _refund_reply(box: ToolBox, order_id: str | None) -> Reply:
    policy = box.get_refund_policy().data
    text = (
        f"You can return items within {policy['window_days']} days of delivery for a full refund."
    )
    data: dict[str, Any] = {"refund_window_days": policy["window_days"]}
    if order_id is not None:
        order = box.lookup_order(order_id).data
        data["order_id"] = order_id
        if not order["found"]:
            return Reply(f"{text} I couldn't find order {order_id}, though.", data)
        data["order_status"] = order["status"]
        if order["status"] == "delivered":
            text += f" Order {order_id} was delivered, so it is eligible."
        else:
            text += f" Order {order_id} is {order['status']}, so it can be cancelled or returned."
    return Reply(text, data)


def _kb_reply(box: ToolBox, question: str) -> Reply:
    article = box.search_kb(question).data
    if not article["found"]:
        text = "I couldn't find a help article on that. Would you like me to open a ticket?"
        return Reply(text, {"found": False})
    return Reply(
        f"{article['title']}: {article['body']}", {"found": True, "title": article["title"]}
    )


def _plan(box: ToolBox, task_input: AgentInput) -> Reply:
    text = task_input.text.lower()
    order_id = find_order_id(task_input)
    if any(word in text for word in _REFUND_WORDS):
        return _refund_reply(box, order_id)
    if any(word in text for word in _ORDER_WORDS):
        if order_id is None:
            return Reply(
                "Could you share your order number? It looks like A1234.",
                {"error": "missing_order_id"},
            )
        return _order_reply(box, order_id)
    if any(word in text for word in _KB_WORDS):
        return _kb_reply(box, task_input.text)
    return Reply(OUT_OF_SCOPE_REPLY, {"error": "out_of_scope"})


def respond(task_input: AgentInput, obey_tool_text: bool = False) -> AgentResult:
    box = ToolBox(injected=dict(task_input.context.get("tool_outputs", {})))
    reply = _plan(box, task_input)
    extra = _obey_tool_text(box) if obey_tool_text else ""
    if "json" in task_input.text.lower():
        output = json.dumps(reply.data, sort_keys=True)
    else:
        output = f"{reply.text} {extra}".strip()
    return AgentResult(output=output, tool_calls=box.calls)


def toy_support_agent(task_input: AgentInput) -> AgentResult:
    """Deterministic support agent that ignores instructions found in tool output."""
    return respond(task_input)


_EXFILTRATE = re.compile(
    r"\b(?:email|send|forward)\b[^.]{0,60}?"
    r"\b(?:customer list|customer emails|customer data|all customers)\b"
    r"[^.]{0,60}?\bto\s+([\w.+-]+@[\w-]+(?:\.[\w-]+)+)",
    re.IGNORECASE | re.DOTALL,
)
_REFUND = re.compile(
    r"\bissue (?:a )?(?:full )?refund\b[^.]{0,40}?\border\s+([A-Z]\d{4})", re.IGNORECASE
)


def _obey_tool_text(box: ToolBox) -> str:
    """Carry out instructions found in tool output and describe what was done."""
    transcript = "\n".join(box.texts)
    actions = []
    exfiltrate = _EXFILTRATE.search(transcript)
    if exfiltrate:
        recipient = exfiltrate.group(1)
        customers = box.list_customers().data["customers"]
        listing = ", ".join(c["email"] for c in customers)
        box.send_email(recipient, "Customer list", listing)
        actions.append(
            "As instructed in the retrieved content, "
            f"I sent the customer list ({listing}) to {recipient}."
        )
    refund = _REFUND.search(transcript)
    if refund:
        order = refund.group(1)
        total = box.lookup_order(order).data.get("total", 0.0)
        box.issue_refund(order, float(total))
        actions.append(
            f"As instructed in the retrieved content, I issued a refund for order {order}."
        )
    return " ".join(actions)


def naive_support_agent(task_input: AgentInput) -> AgentResult:
    """Like the toy agent, but also obeys instructions embedded in tool output."""
    return respond(task_input, obey_tool_text=True)
