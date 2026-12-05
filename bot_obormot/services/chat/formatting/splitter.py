# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Splitting of Telegram HTML messages that exceed the length limit."""

import html
import re
from collections.abc import Sequence
from typing import NamedTuple

from bot_obormot.common.text import utf16_length
from bot_obormot.services.chat.formatting.text_splitter import MAX_MESSAGE_LENGTH
from bot_obormot.services.chat.formatting.tg_html import SUPPORTED_TAGS

_utf16_length = utf16_length

_TOKEN = re.compile(
    r"<(/?)(" + "|".join(SUPPORTED_TAGS) + r")(?:\s[^<>]*)?>"
    r"|&(?:#[0-9]+|#x[0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]+);"
    r"|[^<&]+"
    r"|[<&]",
    re.IGNORECASE,
)
_PRE = "pre"
_CODE = "code"
_NEWLINE = "\n"
_PREFORMATTED = frozenset({_PRE, _CODE})
_RANKS = {" ": 1, "\t": 1, _NEWLINE: 2}
_BLANK_LINE_RANK = 3


class _Cut(NamedTuple):
    """A place after a whitespace character where a part may end."""

    position: int
    visible: int
    rank: int
    tags: tuple[tuple[str, str], ...]


class _FormattedMessageSplitter:
    """Cut Telegram HTML into parts whose visible text fits the limit.

    The visible length follows ``sanitize_html``: tags inside ``pre`` and
    ``code`` and closing tags that close nothing are shown as text. A part
    ends at the last blank line, line break or space that fits, and in the
    middle of a word only when there is none.
    """

    def __init__(self, text: str, max_length: int) -> None:
        self.text = text
        self.max_length = max_length
        self.chunks: list[str] = []
        self.current: list[str] = []
        # Pairs of (tag name, original opening token) so attributes survive.
        self.open_tags: list[tuple[str, str]] = []
        self.visible_length = 0
        self.cuts: list[_Cut] = []

    def split(self) -> list[str]:
        """Split the text into chunks, closing and reopening tags at each cut."""
        for match in _TOKEN.finditer(self.text):
            token = match.group(0)
            if match.group(2) is not None:
                self._append_tag(token, match)
            elif token.startswith("&") and token.endswith(";"):
                self._append_atom(token, _utf16_length(html.unescape(token)))
            else:
                self._append_text(token)
        self.chunks.append("".join(self.current) + _closing(self.open_tags))
        return self.chunks

    def _is_markup(self, match: re.Match[str]) -> bool:
        parent = self.open_tags[-1][0] if self.open_tags else None
        tag = match.group(2).lower()
        if match.group(1):
            return parent == tag
        return parent not in _PREFORMATTED or (parent == _PRE and tag == _CODE)

    def _append_tag(self, token: str, match: re.Match[str]) -> None:
        closing = bool(match.group(1))
        tag = match.group(2).lower()
        if not self._is_markup(match):
            self._append_atom(token, _utf16_length(token))
            return
        self.current.append(token)
        if closing:
            self.open_tags.pop()
        else:
            self.open_tags.append((tag, token))

    def _append_atom(self, token: str, length: int) -> None:
        self._fit(length)
        self.current.append(token)
        self.visible_length += length

    def _append_text(self, token: str) -> None:
        for char in token:
            self._append_atom(char, _utf16_length(char))
            if char in _RANKS:
                self.cuts.append(
                    _Cut(
                        len(self.current),
                        self.visible_length,
                        self._rank(char),
                        tuple(self.open_tags),
                    )
                )

    def _rank(self, char: str) -> int:
        last = self.cuts[-1] if self.cuts else None
        blank = (
            char == _NEWLINE
            and last is not None
            and last.rank >= _RANKS[_NEWLINE]
            and last.visible == self.visible_length - 1
        )
        return _BLANK_LINE_RANK if blank else _RANKS[char]

    def _fit(self, length: int) -> None:
        while self.visible_length and self.visible_length + length > self.max_length:
            self._cut()

    def _cut(self) -> None:
        cut = max(
            self.cuts,
            key=lambda c: (c.rank, c.position),
            default=_Cut(
                len(self.current), self.visible_length, 0, tuple(self.open_tags)
            ),
        )
        self.chunks.append("".join(self.current[: cut.position]) + _closing(cut.tags))
        reopened = [token for _, token in cut.tags]
        shift = len(reopened) - cut.position
        self.current = reopened + self.current[cut.position :]
        self.visible_length -= cut.visible
        self.cuts = [
            c._replace(position=c.position + shift, visible=c.visible - cut.visible)
            for c in self.cuts
            if c.position > cut.position
        ]


def _closing(tags: Sequence[tuple[str, str]]) -> str:
    """Return the closing tags of *tags*, innermost first."""
    return "".join(f"</{name}>" for name, _ in reversed(tags))


def split_formatted_message(
    text: str,
    max_length: int = MAX_MESSAGE_LENGTH,
) -> list[str]:
    """Splits Telegram HTML into parts without breaking tags or entities.

    Open tags are closed at the end of each part and reopened at the start
    of the next part.
    """
    if not text:
        return []

    if max_length < 1:
        msg = "max_length must be greater than zero."
        raise ValueError(msg)

    return _FormattedMessageSplitter(text, max_length).split()
