# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""URL schemes that formatted replies may turn into links."""

import re

_SAFE_URL = re.compile(r"^(?:https?://|tg://|mailto:)\S+$", re.IGNORECASE)


def is_safe_url(url: str) -> bool:
    """Return whether *url* uses an allowed scheme: http, https, tg or mailto."""
    return _SAFE_URL.match(url) is not None


__all__ = ["is_safe_url"]
