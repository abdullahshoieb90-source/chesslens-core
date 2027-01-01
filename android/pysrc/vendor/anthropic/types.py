"""Lightweight response/serialisation objects for the Anthropic shim.

They only implement what the application touches: `.content` blocks, `.text`,
`.type`, `.input`, `.stop_reason`, `.model_dump()` and the model-list fields.
"""

from __future__ import annotations

from typing import Any


class _Base:
    """Block/item base with the SDK's `model_dump()` serialisation helper."""

    def model_dump(self, **_kwargs: Any) -> dict:
        data = getattr(self, "_data", None)
        return {k: _dump(v) for k, v in data.items()} if data else {}

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.__class__.__name__}({self.model_dump()!r})"


def _dump(value: Any) -> Any:
    """Recursively turn blocks into plain JSON-able values."""
    if isinstance(value, list):
        return [_dump(v) for v in value]
    if isinstance(value, _Base):
        return value.model_dump()
    return value


class TextBlock(_Base):
    type = "text"

    def __init__(self, text: str = "") -> None:
        self.text = text
        self._data = {"type": "text", "text": text}


class ToolUseBlock(_Base):
    type = "tool_use"

    def __init__(self, id: str = "", name: str = "", input: dict | None = None) -> None:
        self.id = id
        self.name = name
        self.input = input or {}
        self._data = {"type": "tool_use", "id": id, "name": name, "input": self.input}


class RawBlock(_Base):
    """Any block type we do not model (thinking, redacted_thinking, …).

    Kept verbatim so it can be echoed back to the API unchanged.
    """

    def __init__(self, kind: str, data: dict) -> None:
        self.type = kind
        self._data = dict(data)


class Message(_Base):
    type = "message"

    def __init__(
        self,
        content: list,
        stop_reason: str | None = None,
        *,
        role: str = "assistant",
        model: str | None = None,
        usage: dict | None = None,
        extra: dict | None = None,
    ) -> None:
        self.content = content
        self.stop_reason = stop_reason
        self.role = role
        self.model = model
        self.usage = usage or {}
        self._data = {
            "type": "message",
            "role": role,
            "content": content,
            "stop_reason": stop_reason,
            "model": model,
            **(extra or {}),
        }


class Model(_Base):
    """Entry of `GET /v1/models`."""

    def __init__(self, id: str, created_at=None, display_name: str | None = None) -> None:
        self.id = id
        self.created_at = created_at
        self.display_name = display_name
        self._data = {"id": id, "display_name": display_name}
