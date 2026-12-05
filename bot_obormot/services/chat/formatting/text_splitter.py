# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Splitting of plain text at block, line and word boundaries."""

import re
from collections.abc import Callable

from bot_obormot.common.text import utf16_length

# The longest Telegram message part the bot sends, in UTF-16 code units.
MAX_MESSAGE_LENGTH = 3900

_BLANK = re.compile(r"^[ \t]*$")


class _BlockCollector:
    """Collect lines into (block, separator-after) pairs."""

    def __init__(self) -> None:
        self.blocks: list[tuple[str, str]] = []
        self._current: list[str] = []
        self._blank_run = 0

    def _flush(self) -> None:
        if self._current:
            self.blocks.append(("\n".join(self._current), "\n"))
            self._current.clear()

    def _start_block(self) -> None:
        if self._blank_run and self.blocks:
            self.blocks[-1] = (self.blocks[-1][0], "\n" * (self._blank_run + 1))
        self._blank_run = 0

    def add_blank(self) -> None:
        """End the current block and count the blank line."""
        self._flush()
        self._blank_run += 1

    def add_line(self, line: str) -> None:
        """Add a non-blank line to the current block."""
        if not self._current:
            self._start_block()
        self._current.append(line)

    def finish(self) -> list[tuple[str, str]]:
        """End the last block and return all blocks."""
        self._flush()
        return self.blocks


def _parse_blocks(text: str) -> list[tuple[str, str]]:
    """Split text into (block, separator-after) pairs.

    The separator holds the exact newlines that followed the block.
    """
    collector = _BlockCollector()
    for line in text.split("\n"):
        if _BLANK.match(line):
            collector.add_blank()
        else:
            collector.add_line(line)
    return collector.finish()


def _hard_split(text: str, max_length: int) -> list[str]:
    """Split one long line by words, falling back to characters."""
    pieces: list[str] = []
    rest = text

    while utf16_length(rest) > max_length:
        used = 0
        cut = 0

        for position, char in enumerate(rest):
            size = utf16_length(char)
            if used + size > max_length:
                break
            used += size
            cut = position + 1

        # Always make progress, even if one character exceeds the limit.
        cut = max(cut, 1)
        space = rest.rfind(" ", 0, cut)
        if space > cut // 2:
            cut = space + 1

        pieces.append(rest[:cut].rstrip())
        rest = rest[cut:]

    if rest:
        pieces.append(rest)

    return pieces


def _fit_piece(
    piece: str,
    max_length: int,
    split: Callable[[str, int], list[str]],
) -> tuple[list[str], str]:
    """Return the full parts of an oversized *piece* and the part that is left."""
    if utf16_length(piece) <= max_length:
        return [], piece
    *head, tail = split(piece, max_length)
    return head, tail


def _split_lines(block: str, max_length: int) -> list[str]:
    pieces: list[str] = []
    current = ""

    for line in block.split("\n"):
        candidate = f"{current}\n{line}" if current else line

        if utf16_length(candidate) <= max_length:
            current = candidate
            continue

        if current:
            pieces.append(current)

        head, current = _fit_piece(line, max_length, _hard_split)
        pieces.extend(head)

    if current:
        pieces.append(current)

    return pieces


def split_plain_message(text: str, max_length: int = MAX_MESSAGE_LENGTH) -> list[str]:
    """Split plain text into parts of at most *max_length* UTF-16 units.

    Parts end at blank lines, line breaks or spaces where possible.
    """
    if max_length < 1:
        msg = "max_length must be greater than zero."
        raise ValueError(msg)

    text = text.replace("\r\n", "\n").strip()

    if not text:
        return []

    chunks: list[str] = []
    current = ""
    pending_separator = ""

    for block, separator in _parse_blocks(text):
        candidate = f"{current}{pending_separator}{block}" if current else block

        if utf16_length(candidate) <= max_length:
            current = candidate
            pending_separator = separator
            continue

        if current:
            chunks.append(current)

        head, current = _fit_piece(block, max_length, _split_lines)
        chunks.extend(head)
        pending_separator = separator

    if current:
        chunks.append(current)

    return [chunk for chunk in chunks if chunk.strip()]


__all__ = ["MAX_MESSAGE_LENGTH", "split_plain_message"]
