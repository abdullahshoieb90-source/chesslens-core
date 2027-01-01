"""A small async OpenAI-compatible client built on httpx.

Covers the three wire formats the server speaks, all through one base URL:

  * Chat Completions  — POST {base}/chat/completions
  * Responses         — POST {base}/responses
  * Model listing     — GET  {base}/models

Because any OpenAI-compatible endpoint (OpenRouter, Gemini, …) is just a
different base URL, this also serves those providers on Android.
"""

from __future__ import annotations

import os
from typing import Any, AsyncIterator

import httpx

from ._exceptions import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
)
from .types import ChatCompletion, Model, Response

DEFAULT_BASE_URL = "https://api.openai.com/v1"


def _raise_for_status(status: int, body: str) -> None:
    if status < 400:
        return
    message = body.strip()[:500] or f"HTTP {status}"
    if status == 400:
        raise BadRequestError(message, status_code=status)
    if status == 401:
        raise AuthenticationError(message, status_code=status)
    if status == 403:
        raise PermissionDeniedError(message, status_code=status)
    if status == 404:
        raise NotFoundError(message, status_code=status)
    if status == 429:
        raise RateLimitError(message, status_code=status)
    if status >= 500:
        raise InternalServerError(message, status_code=status)
    raise APIStatusError(message, status_code=status)


class _Completions:
    def __init__(self, client: "AsyncOpenAI") -> None:
        self._client = client

    async def create(self, **kwargs: Any) -> ChatCompletion:
        payload = {k: v for k, v in kwargs.items() if v is not None}
        data = await self._client._request("POST", "/chat/completions", json=payload)
        return ChatCompletion(data)


class _Chat:
    def __init__(self, client: "AsyncOpenAI") -> None:
        self.completions = _Completions(client)


class _Responses:
    def __init__(self, client: "AsyncOpenAI") -> None:
        self._client = client

    async def create(self, **kwargs: Any) -> Response:
        payload = {k: v for k, v in kwargs.items() if v is not None}
        data = await self._client._request("POST", "/responses", json=payload)
        return Response(data)


class _ModelList:
    def __init__(self, client: "AsyncOpenAI", params: dict | None = None) -> None:
        self._client = client
        self._params = params or {}

    async def __aiter__(self) -> AsyncIterator[Model]:
        data = await self._client._request("GET", "/models", params=self._params)
        for entry in data.get("data") or []:
            if isinstance(entry, str):
                yield Model({"id": entry})
            else:
                yield Model(entry)


class _Models:
    def __init__(self, client: "AsyncOpenAI") -> None:
        self._client = client

    def list(self, **params: Any) -> _ModelList:
        return _ModelList(self._client, params)


class AsyncOpenAI:
    """Stand-in for `openai.AsyncOpenAI`."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float | None = None,
        **_ignored: Any,
    ) -> None:
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout or 600.0
        self.chat = _Chat(self)
        self.responses = _Responses(self)
        self.models = _Models(self)

    def with_options(self, *, timeout: float | None = None, **_ignored: Any) -> "AsyncOpenAI":
        return AsyncOpenAI(api_key=self.api_key, base_url=self.base_url, timeout=timeout or self.timeout)

    @property
    def _headers(self) -> dict[str, str]:
        headers = {"content-type": "application/json", "accept": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        return headers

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
