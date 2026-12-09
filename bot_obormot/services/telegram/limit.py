# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""The largest Telegram file that the bot downloads."""

from dataclasses import dataclass

_MEBIBYTE = 1024 * 1024


@dataclass(frozen=True, slots=True)
class FileLimit:
    """The largest file that the bot downloads, in whole mebibytes.

    The limit keeps its unit in one place, so the size checks count bytes and
    the user-facing texts name megabytes.
    """

    megabytes: int

    def fits(self, size: int) -> bool:
        """Return whether a file of the given byte size is within the limit."""
        return size <= self.megabytes * _MEBIBYTE
