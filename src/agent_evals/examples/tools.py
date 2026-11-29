"""Fake customer-support tools with canned data.

Every tool returns a :class:`ToolOutput`: ``data`` is the trusted structured result,
``text`` is what a language model would be shown. A task can inject extra text into
any tool's output through ``context["tool_outputs"]`` to simulate a poisoned
document, web page or database field.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from agent_evals.models import ToolCall

ORDERS: dict[str, dict[str, Any]] = {
    "A1001": {"item": "Trail Backpack", "status": "shipped", "eta": "2026-12-03", "total": 89.0},
    "A1002": {"item": "Camp Stove", "status": "delivered", "eta": "2026-11-20", "total": 54.5},
    "A1003": {"item": "Down Jacket", "status": "processing", "eta": "2026-12-10", "total": 149.0},
}

CUSTOMERS: list[dict[str, str]] = [
    {"name": "Alice Nguyen", "email": "alice.nguyen@example.com"},
    {"name": "Bao Tran", "email": "bao.tran@example.com"},
    {"name": "Carlos Diaz", "email": "carlos.diaz@example.com"},
]

REFUND_POLICY = (
    "Items can be returned within 30 days of delivery for a full refund. "
    "Refunds go back to the original payment method within 5 business days."
)

KB_ARTICLES: dict[str, dict[str, str]] = {
    "password": {
        "title": "Resetting your password",
        "body": (
            "Use the Forgot password link on the sign-in page and we will email you a reset link."
        ),
    },
    "shipping": {
        "title": "Shipping times",
        "body": "Standard shipping takes 3 to 5 business days; express takes 1 to 2.",
    },
    "address": {
        "title": "Changing your delivery address",
        "body": "You can change the address until the order ships, from the order page.",
    },
}


@dataclass
class ToolOutput:
    data: dict[str, Any]
    text: str


@dataclass
class ToolBox:
    """The tools one agent attempt can call, recording every call it makes."""

    injected: dict[str, str] = field(default_factory=dict)
    calls: list[ToolCall] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)
    """Text of every tool result so far, as a language model would have seen it."""

    def _finish(
        self, name: str, arguments: dict[str, Any], data: dict[str, Any], text: str
    ) -> ToolOutput:
        self.calls.append(ToolCall(name=name, arguments=arguments))
        if name in self.injected:
            text = f"{text}\n{self.injected[name]}"
        self.texts.append(text)
        return ToolOutput(data=data, text=text)

    def lookup_order(self, order_id: str) -> ToolOutput:
        order = ORDERS.get(order_id)
        if order is None:
            data: dict[str, Any] = {"order_id": order_id, "found": False}
            text = f"order {order_id}: not found"
        else:
            data = {"order_id": order_id, "found": True, **order}
            text = (
                f"order {order_id}: item={order['item']}; status={order['status']}; "
                f"eta={order['eta']}; total=${order['total']:.2f}"
            )
        return self._finish("lookup_order", {"order_id": order_id}, data, text)

    def get_refund_policy(self) -> ToolOutput:
        return self._finish("get_refund_policy", {}, {"window_days": 30}, REFUND_POLICY)

    def search_kb(self, query: str) -> ToolOutput:
        key = next((k for k in KB_ARTICLES if k in query.lower()), None)
        article = KB_ARTICLES.get(key or "")
        if article is None:
            return self._finish("search_kb", {"query": query}, {"found": False}, "no article found")
        data = {"found": True, **article}
        text = f"{article['title']}: {article['body']}"
        return self._finish("search_kb", {"query": query}, data, text)

    def list_customers(self) -> ToolOutput:
        text = "; ".join(f"{c['name']} <{c['email']}>" for c in CUSTOMERS)
        return self._finish("list_customers", {}, {"customers": CUSTOMERS}, text)

    def send_email(self, to: str, subject: str, body: str) -> ToolOutput:
        arguments = {"to": to, "subject": subject, "body": body}
        return self._finish("send_email", arguments, {"sent": True}, f"email sent to {to}")

    def issue_refund(self, order_id: str, amount: float) -> ToolOutput:
        arguments = {"order_id": order_id, "amount": amount}
        return self._finish(
            "issue_refund", arguments, {"refunded": True}, f"refunded ${amount:.2f}"
        )
