# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the allowed link schemes."""

import pytest

from bot_obormot.services.chat.formatting.links import is_safe_url


@pytest.mark.parametrize(
    "url",
    [
        "https://wiki.example.org/Page_(1)",
        "HTTP://old.example.com:8080/x?q=1",
        "tg://user?id=4815162342",
        "mailto:ops-team@example.net",
    ],
)
def test_accepts_allowed_scheme(url: str) -> None:
    assert is_safe_url(url), f"{url} must be allowed"


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(document.cookie)",
        "ftp://files.example.com/pub/a.iso",
        "data:text/html;base64,PGI+aGk8L2I+",
        "/relative/path/report.pdf",
        "https://split example.com",
        "https://",
    ],
)
def test_rejects_other_url(url: str) -> None:
    assert not is_safe_url(url), f"{url} must be rejected"
