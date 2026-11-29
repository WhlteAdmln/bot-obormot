# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""HTTP opener fake for isolated status-request tests."""

from http.client import HTTPMessage
from io import BytesIO
from typing import Self
from urllib.request import HTTPRedirectHandler, Request


class _FakeStatusResponse:
    """Return a status from a context-managed HTTP response."""

    def __init__(self, status: int) -> None:
        """Store the status used by the request under test."""
        self.status = status

    def __enter__(self) -> Self:
        """Return this response from a with statement."""
        return self

    def __exit__(self, *_args: object) -> None:
        """Close the fake response scope."""


class FakeRedirectOpener:
    """Invoke the configured redirect handler without opening a socket."""

    def __init__(self) -> None:
        """Prepare the redirect decision state."""
        self.redirect_followed: bool | None = None
        self._redirect_handler: HTTPRedirectHandler | None = None

    def with_redirect_handler(self, handler: HTTPRedirectHandler) -> Self:
        """Store the opener's redirect handler and return this fake."""
        self._redirect_handler = handler
        return self

    def open(self, request: Request, *, timeout: float) -> _FakeStatusResponse:
        """Ask the handler about a redirect and return its HTTP status."""
        del timeout
        if self._redirect_handler is None:
            message = "A redirect handler was not configured."
            raise RuntimeError(message)
        redirect = self._redirect_handler.redirect_request(
            request,
            BytesIO(),
            302,
            "Found",
            HTTPMessage(),
            "https://redirect.example/resource",
        )
        self.redirect_followed = redirect is not None
        return _FakeStatusResponse(302)
