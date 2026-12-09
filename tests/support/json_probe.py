# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Fake of the JSON probe that doctor uses to read the context size."""

from collections.abc import Mapping


class FakeJsonProbe:
    """Record the requests doctor sends and answer them with one JSON body."""

    def __init__(self, body: object, *, only: str | None = None) -> None:
        """Answer every URL, or only the URL in `only`, with the body."""
        self.body = body
        self.only = only
        self.urls: list[str] = []
        self.headers: list[Mapping[str, str]] = []

    def __call__(self, url: str, headers: Mapping[str, str], timeout: float) -> object:
        """Record the request and return the body, or None for another URL."""
        _ = timeout
        self.urls.append(url)
        self.headers.append(headers)
        return self.body if self.only in {None, url} else None
