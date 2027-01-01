"""Pure-Python stand-in for the Anthropic Python SDK (Android builds).

The real SDK depends on `jiter` and `pydantic-core`, which ship as binary
extension modules with no Android wheels, so the APK uses this shim instead. It
implements the same small surface the server uses — `AsyncAnthropic`,
`messages.create`, `models.list`, `with_options` — and the same exception names.

It is only on `sys.path` in the Android build (android/pysrc/vendor).
"""

from __future__ import annotations

from . import types
from ._client import AsyncAnthropic
from ._exceptions import (
    APIConnectionError,
    APIError,
    APIStatusError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    NotFoundError,
    OverloadedError,
    PermissionDeniedError,
    RateLimitError,
)

__version__ = "0.0.0+chesslens-android"

# `Anthropic` is the sync client in the real SDK; nothing here uses it, but the
# alias keeps imports from failing if a caller reaches for it.
Anthropic = AsyncAnthropic

__all__ = [
    "Anthropic",
    "AsyncAnthropic",
    "APIConnectionError",
    "APIError",
    "APIStatusError",
    "AuthenticationError",
    "BadRequestError",
    "InternalServerError",
    "NotFoundError",
    "OverloadedError",
    "PermissionDeniedError",
    "RateLimitError",
    "types",
]
