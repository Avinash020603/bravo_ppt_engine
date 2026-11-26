"""Error types and helpers that turn validation failures into field-specific messages."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError


@dataclass(frozen=True)
class Issue:
    """One validation problem or notice, addressed by a dotted JSON path."""

    path: str
    message: str
    code: str = "invalid"

    def as_dict(self) -> dict[str, str]:
        return {"path": self.path, "message": self.message, "code": self.code}


@dataclass
class PayloadInvalidError(Exception):
    errors: list[Issue]
    warnings: list[Issue] = field(default_factory=list)

    def __str__(self) -> str:  # pragma: no cover - convenience only
        return "; ".join(f"{i.path}: {i.message}" for i in self.errors)


def _loc_to_path(loc: tuple[Any, ...]) -> str:
    parts: list[str] = []
    for item in loc:
        if isinstance(item, int):
            parts.append(f"[{item}]")
        else:
            parts.append(("." if parts else "") + str(item))
    return "".join(parts) or "$"


def issues_from_pydantic(exc: ValidationError) -> list[Issue]:
    issues = []
    for err in exc.errors(include_url=False, include_input=False):
        msg = err.get("msg", "invalid value")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        issues.append(Issue(path=_loc_to_path(tuple(err.get("loc", ()))), message=msg, code=err.get("type", "invalid")))
    return issues
