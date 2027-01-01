"""Pure-Python stand-in for the OpenAI Python SDK (Android builds).

The real SDK needs `jiter` and `pydantic-core` binary wheels that do not exist
for Android, so the APK uses this httpx-based shim instead. It exposes the same
surface the server uses: `AsyncOpenAI`, `chat.completions.create`,
`responses.create`, `models.list`, `with_options`, and the same exception names.

It is only on `sys.path` in the Android build (android/pysrc/vendor).
"""

from __future__ import annotations

from . import types
from ._client import AsyncOpenAI
from ._exceptions import (
    APIConnectionError,
    APIError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
)

__version__ = "0.0.0+chesslens-android"

# Nothing here uses the synchronous client; the alias keeps imports working.
OpenAI = AsyncOpenAI

__all__ = [
    "OpenAI",
    "AsyncOpenAI",
    "APIConnectionError",
    "APIError",
    "APIStatusError",
    "AuthenticationError",
    "BadRequestError",
    "InternalServerError",
    "NotFoundError",
    "PermissionDeniedError",
    "RateLimitError",
    "types",
]
