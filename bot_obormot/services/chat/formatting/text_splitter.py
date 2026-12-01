# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Splitting of Markdown and plain text without breaking code blocks."""

import re
from collections.abc import Callable
from functools import partial

from bot_obormot.common.text import utf16_length

# The longest Telegram message part the bot sends, in UTF-16 code units.
MAX_MESSAGE_LENGTH = 3900

_FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}+|~{3,}+)[^\n]*$")
_BLANK = re.compile(r"^[ \t]*$")


def _closing_fence(marker: str) -> re.Pattern[str]:
    """Return the pattern of a line that closes a fence opened by *marker*."""
    return re.compile(rf"^[ ]{{0,3}}{re.escape(marker[0])}{{{len(marker)},}}[ \t]*$")


def _fence_end(lines: list[str], start: int, marker: str) -> int:
    """Return the index of the last line of the fenced block opened at *start*."""
    closing = _closing_fence(marker)
    end = start + 1
    while end < len(lines) and not closing.match(lines[end]):
        end += 1
    return min(end, len(lines) - 1)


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

    def add_fence(self, lines: list[str]) -> None:
        """Add a whole fenced code block as one block."""
        self._flush()
        self._start_block()
        self._current.extend(lines)
        self._flush()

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


def _parse_blocks(text: str, *, fences: bool) -> list[tuple[str, str]]:
    """Split text into (block, separator-after) pairs; fenced code stays whole.

    The separator holds the exact newlines that followed the block.
    """
    lines = text.split("\n")
    collector = _BlockCollector()
    index = 0

    while index < len(lines):
        line = lines[index]
        opening = _FENCE_OPEN.match(line) if fences else None

        if opening:
            end = _fence_end(lines, index, opening.group(1))
            collector.add_fence(lines[index : end + 1])
            index = end + 1
            continue

        if _BLANK.match(line):
            collector.add_blank()
        else:
            collector.add_line(line)
        index += 1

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


def _split_fenced(block: str, max_length: int) -> list[str]:
    """Split a fenced code block and repeat the fence in every part."""
    lines = block.split("\n")
    opening = lines[0]
    marker_match = _FENCE_OPEN.match(opening)
    marker = marker_match.group(1) if marker_match else "```"
    has_closing = len(lines) > 1 and _closing_fence(marker).match(lines[-1])
    body = lines[1:-1] if has_closing else lines[1:]
    budget = max_length - utf16_length(opening) - utf16_length(marker) - 2

    if budget < 1:
        return _split_lines(block, max_length)

    parts = _split_lines("\n".join(body), budget) or [""]
    return [f"{opening}\n{part}\n{marker}" for part in parts]


def _split_block(block: str, max_length: int, *, fences: bool) -> list[str]:
    if fences and _FENCE_OPEN.match(block.split("\n", 1)[0]):
        return _split_fenced(block, max_length)
    return _split_lines(block, max_length)


def split_markdown_message(
    text: str,
    max_length: int = MAX_MESSAGE_LENGTH,
    *,
    fences: bool = True,
) -> list[str]:
    """Split Markdown (or plain text) into parts of at most *max_length*.

    Parts end at block boundaries where possible. Fenced code blocks are not
    cut in the middle; an oversized block is closed and reopened instead.
    The original text is preserved so that it can be sent as a fallback.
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

    for block, separator in _parse_blocks(text, fences=fences):
        candidate = f"{current}{pending_separator}{block}" if current else block

        if utf16_length(candidate) <= max_length:
            current = candidate
            pending_separator = separator
            continue

        if current:
            chunks.append(current)

        head, current = _fit_piece(
            block, max_length, partial(_split_block, fences=fences)
        )
        chunks.extend(head)
        pending_separator = separator

    if current:
        chunks.append(current)

    return [chunk for chunk in chunks if chunk.strip()]


def split_plain_message(text: str, max_length: int = MAX_MESSAGE_LENGTH) -> list[str]:
    """Split plain text into parts of at most *max_length* UTF-16 units."""
    return split_markdown_message(text, max_length, fences=False)


__all__ = ["split_markdown_message", "split_plain_message"]
