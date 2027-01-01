"""A small async Anthropic Messages client built on httpx.

Only the surface the app uses is implemented: `messages.create`,
`models.list` and `with_options`. Everything is plain Python so it runs under
CPython on Android, where the real SDK's binary dependencies are unavailable.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, AsyncIterator

import httpx

from ._exceptions import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    OverloadedError,
    PermissionDeniedError,
    RateLimitError,
)
from .types import Message, Model, RawBlock, TextBlock, ToolUseBlock

DEFAULT_BASE_URL = "https://api.anthropic.com"
API_VERSION = "2023-06-01"
MODELS_PAGE_LIMIT = 1000


def _raise_for_status(status: int, body: str) -> None:
    """Mirror the SDK's status → exception mapping (only what callers catch)."""
    if status < 400:
        return
    message = body.strip()[:500] or f"HTTP {status}"
    if status == 400:
        raise BadRequestError(message, status_code=status)
    if status == 401:
        raise AuthenticationError(message, status_code=status)
    if status == 403:
        raise PermissionDeniedError(message, status_code=status)
    if status == 429:
        raise RateLimitError(message, status_code=status)
    if status == 529:
        raise OverloadedError(message, status_code=status)
    if status >= 500:
        raise InternalServerError(message, status_code=status)
    raise APIStatusError(message, status_code=status)


def _serialise_content(content: Any) -> Any:
    """Turn blocks back into the wire format before sending them again."""
    if isinstance(content, list):
        return [_serialise_content(item) for item in content]
    if isinstance(content, dict):
        return {k: _serialise_content(v) for k, v in content.items()}
    dump = getattr(content, "model_dump", None)
    if callable(dump):
        return dump()
    return content


def _parse_block(data: dict) -> Any:
    kind = data.get("type")
    if kind == "text":
        return TextBlock(data.get("text") or "")
    if kind == "tool_use":
        return ToolUseBlock(data.get("id") or "", data.get("name") or "", data.get("input") or {})
    return RawBlock(kind or "unknown", data)


def _parse_message(data: dict) -> Message:
    blocks = [_parse_block(b) for b in data.get("content") or []]
    extra = {k: v for k, v in data.items() if k not in {"content", "stop_reason", "role", "model", "usage"}}
    return Message(
        blocks,
        stop_reason=data.get("stop_reason"),
        role=data.get("role") or "assistant",
        model=data.get("model"),
        usage=data.get("usage") or {},
        extra=extra,
    )


def _parse_created(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


class _Models:
    """`client.models.list()` — answers with an async-iterable page."""

    def __init__(self, client: "AsyncAnthropic") -> None:
        self._client = client

    def list(self) -> "_ModelList":
        return _ModelList(self._client)

    async def retrieve(self, model_id: str) -> Model:
        data = await self._client._request("GET", f"/v1/models/{model_id}")
        return Model(
            id=data.get("id", model_id),
            created_at=_parse_created(data.get("created_at")),
            display_name=data.get("display_name"),
        )


class _ModelList:
    def __init__(self, client: "AsyncAnthropic") -> None:
        self._client = client

    async def __aiter__(self) -> AsyncIterator[Model]:
        after: str | None = None
        while True:
            params: dict[str, Any] = {"limit": MODELS_PAGE_LIMIT}
            if after:
                params["after_id"] = after
            data = await self._client._request("GET", "/v1/models", params=params)
            for entry in data.get("data") or []:
                yield Model(
                    id=entry.get("id", ""),
                    created_at=_parse_created(entry.get("created_at")),
                    display_name=entry.get("display_name"),
                )
            if not data.get("has_more"):
                return
            after = data.get("last_id")
            if not after:
                return


class _Messages:
    def __init__(self, client: "AsyncAnthropic") -> None:
        self._client = client

    async def create(self, **kwargs: Any) -> Message:
        payload = {k: v for k, v in kwargs.items() if v is not None}
        if "messages" in payload:
            payload["messages"] = [
                {
                    **{k: v for k, v in m.items() if k != "content"},
                    "content": _serialise_content(m.get("content")),
                }
                for m in payload["messages"]
            ]
        data = await self._client._request("POST", "/v1/messages", json=payload)
        return _parse_message(data)


class AsyncAnthropic:
    """Stand-in for `anthropic.AsyncAnthropic`."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float | None = None,
        **_ignored: Any,
    ) -> None:
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout or 600.0
        self.messages = _Messages(self)
        self.models = _Models(self)

    # -- plumbing ------------------------------------------------------
    def with_options(self, *, timeout: float | None = None, **_ignored: Any) -> "AsyncAnthropic":
        return AsyncAnthropic(api_key=self.api_key, base_url=self.base_url, timeout=timeout or self.timeout)

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": self.api_key,
            "anthropic-version": API_VERSION,
            "content-type": "application/json",
            "accept": "application/json",
        }

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict:
        url = self.base_url + path
        timeout = httpx.Timeout(self.timeout, connect=20.0)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.request(method, url, headers=self._headers, **kwargs)
        except httpx.HTTPError as exc:
            raise APIConnectionError(str(exc)) from exc
        _raise_for_status(response.status_code, response.text)
        try:
            return response.json()
        except ValueError as exc:
            raise APIStatusError("Malformed JSON from provider", status_code=response.status_code) from exc
