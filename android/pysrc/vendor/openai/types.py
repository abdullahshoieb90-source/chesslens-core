"""Response objects for the OpenAI shim (Chat Completions and Responses API)."""

from __future__ import annotations

from typing import Any


def _dump(value: Any) -> Any:
    if isinstance(value, list):
        return [_dump(v) for v in value]
    if isinstance(value, dict):
        return {k: _dump(v) for k, v in value.items()}
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        return dump()
    return value


class _Base:
    def model_dump(self, exclude_none: bool = False, **_kwargs: Any) -> dict:
        data = {k: _dump(v) for k, v in (getattr(self, "_data", None) or {}).items()}
        if exclude_none:
            data = {k: v for k, v in data.items() if v is not None}
        return data

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.__class__.__name__}({self.model_dump()!r})"


# ---------------------------------------------------------------------------
# Chat Completions
# ---------------------------------------------------------------------------
class Function(_Base):
    def __init__(self, name: str = "", arguments: str = "") -> None:
        self.name = name
        self.arguments = arguments
        self._data = {"name": name, "arguments": arguments}


class ChatToolCall(_Base):
    def __init__(self, id: str = "", function: Function | None = None) -> None:
        self.id = id
        self.type = "function"
        self.function = function or Function()
        self._data = {"id": id, "type": "function", "function": self.function}


class ChatMessage(_Base):
    def __init__(self, role: str = "assistant", content: str | None = None,
                 tool_calls: list[ChatToolCall] | None = None, extra: dict | None = None) -> None:
        self.role = role
        self.content = content
        self.tool_calls = tool_calls or []
        data = {"role": role, "content": content}
        if self.tool_calls:
            data["tool_calls"] = self.tool_calls
        data.update(extra or {})
        self._data = data


class Choice(_Base):
    def __init__(self, data: dict) -> None:
        message = data.get("message") or {}
        calls = [
            ChatToolCall(
                id=c.get("id", ""),
                function=Function(
                    (c.get("function") or {}).get("name", ""),
                    (c.get("function") or {}).get("arguments", ""),
                ),
            )
            for c in message.get("tool_calls") or []
        ]
        extra = {k: v for k, v in message.items() if k not in {"role", "content", "tool_calls"}}
        self.message = ChatMessage(
            role=message.get("role") or "assistant",
            content=message.get("content"),
            tool_calls=calls,
            extra=extra,
        )
        self.finish_reason = data.get("finish_reason")
        self.index = data.get("index", 0)
        self._data = {"message": self.message, "finish_reason": self.finish_reason, "index": self.index}


class ChatCompletion(_Base):
    def __init__(self, data: dict) -> None:
        self.id = data.get("id")
        self.model = data.get("model")
        self.error = data.get("error")
        self.choices = [Choice(c) for c in data.get("choices") or []]
        self._data = {
            "id": self.id,
            "model": self.model,
            "choices": self.choices,
            "error": self.error,
        }


# ---------------------------------------------------------------------------
# Responses API
# ---------------------------------------------------------------------------
class OutputMessage(_Base):
    type = "message"

    def __init__(self, data: dict) -> None:
        self.id = data.get("id")
        self.role = data.get("role") or "assistant"
        self.content = data.get("content") or []
        self.status = data.get("status")
        self._data = dict(data)

    @property
    def text(self) -> str:
        parts = [
            part.get("text", "")
            for part in self.content
            if isinstance(part, dict) and part.get("type") in ("output_text", "text")
        ]
        return "".join(parts)


class FunctionCallItem(_Base):
    type = "function_call"

    def __init__(self, data: dict) -> None:
        self.id = data.get("id")
        self.call_id = data.get("call_id")
        self.name = data.get("name")
        self.arguments = data.get("arguments")
        self.status = data.get("status")
        self._data = dict(data)


class RawItem(_Base):
    def __init__(self, data: dict) -> None:
        self.type = data.get("type")
        self._data = dict(data)


class Response(_Base):
    def __init__(self, data: dict) -> None:
        self.id = data.get("id")
        self.model = data.get("model")
        self.status = data.get("status")
        self.error = data.get("error")
        self.output = [_parse_item(item) for item in data.get("output") or []]
        # Some compatible providers answer with a plain `output_text`.
        self._output_text = data.get("output_text")
        self._data = dict(data)

    @property
    def output_text(self) -> str:
        if isinstance(self._output_text, str):
            return self._output_text
        return "".join(item.text for item in self.output if isinstance(item, OutputMessage))


def _parse_item(item: dict) -> Any:
    kind = item.get("type")
    if kind == "message":
        return OutputMessage(item)
    if kind in ("function_call", "custom_tool_call"):
        return FunctionCallItem(item)
    return RawItem(item)


class Model(_Base):
    """Entry of `GET /models`."""

    def __init__(self, data: dict) -> None:
        self.id = data.get("id", "")
        self.created = data.get("created")
        self.display_name = data.get("display_name")
        self.name = data.get("name")
        self.owned_by = data.get("owned_by")
        self._data = dict(data)
