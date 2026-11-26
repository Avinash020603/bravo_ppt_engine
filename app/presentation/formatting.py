"""Value formatting. ``None`` always renders as an em dash, never as zero."""

from __future__ import annotations

from datetime import date, datetime

DASH = "—"
MINUS = "−"


def fmt_int(v: int | float | None) -> str:
    return DASH if v is None else f"{int(round(v)):,}"


def fmt_pct(v: float | None, dp: int = 1) -> str:
    return DASH if v is None else f"{v:.{dp}f}%"


def fmt_change(v: float | None, is_new: bool = False, dp: int = 1) -> str:
    """Signed percentage change. 'New' only when the backend explicitly marks it."""
    if v is None:
        return "New" if is_new else DASH
    if round(v, dp) == 0:
        return f"{0:.{dp}f}%"
    sign = "+" if v > 0 else MINUS
    return f"{sign}{abs(v):.{dp}f}%"


def change_arrow(v: float | None) -> str:
    if v is None or round(v, 1) == 0:
        return ""
    return "▲" if v > 0 else "▼"


def direction_word(v: float) -> str:
    if round(v, 1) == 0:
        return "unchanged"
    return "up" if v > 0 else "down"


def fmt_gini(v: float | None) -> str:
    return DASH if v is None else f"{v:.2f}"


def fmt_number(v: float | None, unit: str) -> str:
    if unit == "pct":
        return fmt_pct(v)
    if unit == "ratio":
        return DASH if v is None else f"{v:.2f}"
    return fmt_int(v)


def fmt_date(d: date | datetime | None) -> str:
    if d is None:
        return DASH
    return f"{d.day} {d:%b %Y}"


def truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
