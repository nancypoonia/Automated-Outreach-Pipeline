from __future__ import annotations

from typing import Any


def compact_whitespace(value: str | None) -> str | None:
    if value is None:
        return None
    return " ".join(value.split())


def dot_get(payload: dict[str, Any], path: str) -> Any:
    current: Any = payload
    for part in path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
        if current is None:
            return None
    return current
