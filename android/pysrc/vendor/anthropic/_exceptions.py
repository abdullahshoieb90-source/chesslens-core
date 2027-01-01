"""Exception hierarchy mirroring the parts of the Anthropic SDK we rely on.

Android builds cannot install the real SDK (it depends on binary wheels), so
this module keeps the same names and shapes so `except` clauses behave the same.
"""

from __future__ import annotations


class APIError(Exception):
    """Base class for every error raised by this client."""

    def __init__(self, message: str = "", *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message or self.__class__.__name__

    def __repr__(self) -> str:  # pragma: no cover - trivial
        return f"{self.__class__.__name__}({self.message!r}, status_code={self.status_code!r})"


class APIStatusError(APIError):
    """Non-2xx HTTP response."""


class APIConnectionError(APIError):
    """The request never completed (DNS, TLS, network)."""


class BadRequestError(APIStatusError):
    """400."""


class AuthenticationError(APIStatusError):
    """401 — the API key was rejected."""


class PermissionDeniedError(APIStatusError):
    """403."""


class NotFoundError(APIStatusError):
    """404."""


class RateLimitError(APIStatusError):
    """429."""


class InternalServerError(APIStatusError):
    """5xx."""


class OverloadedError(APIStatusError):
    """529 — the provider is temporarily overloaded."""
