"""Exception hierarchy mirroring the parts of the OpenAI SDK we rely on."""

from __future__ import annotations


class APIError(Exception):
    def __init__(self, message: str = "", *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message or self.__class__.__name__


class APIStatusError(APIError):
    """Non-2xx HTTP response."""


class APIConnectionError(APIError):
    """The request never completed."""


class BadRequestError(APIStatusError):
    pass


class AuthenticationError(APIStatusError):
    pass


class PermissionDeniedError(APIStatusError):
    pass


class NotFoundError(APIStatusError):
    pass


class RateLimitError(APIStatusError):
    pass


class InternalServerError(APIStatusError):
    pass
