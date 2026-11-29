"""Small formatting helpers shared by the renderers."""

from __future__ import annotations


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def interval(low: float, high: float) -> str:
    return f"[{pct(low)}, {pct(high)}]"


def signed_pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:+.1f} pp"


def ms(value: float | None) -> str:
    """Milliseconds; fast calls keep a decimal so 0.3 ms does not render as 0 ms."""
    if value is None:
        return "n/a"
    return f"{value:,.1f} ms" if abs(value) < 10 else f"{value:,.0f} ms"


def signed_ms(value: float | None) -> str:
    return "n/a" if value is None else f"{value:+,.0f} ms"


def usd(value: float | None) -> str:
    return "n/a" if value is None else f"${value:.4f}"


def signed_usd(value: float | None) -> str:
    return "n/a" if value is None else f"{'+' if value >= 0 else '-'}${abs(value):.4f}"


def md_escape(text: str) -> str:
    """Make text safe inside a Markdown table cell."""
    return text.replace("|", "\\|").replace("\n", " ")
