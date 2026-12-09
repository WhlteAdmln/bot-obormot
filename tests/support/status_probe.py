# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Fake of the HTTP status probe that doctor uses to reach the servers."""

from collections.abc import Mapping


class FakeStatusProbe:
    """Record the URLs doctor requests and answer each with one HTTP status."""

    def __init__(self, status: int) -> None:
        """Answer every request with the given HTTP status."""
        self.status = status
        self.urls: list[str] = []

    def __call__(self, url: str, headers: Mapping[str, str], timeout: float) -> int:
        """Record the URL and return the configured status."""
        _ = headers, timeout
        self.urls.append(url)
        return self.status
