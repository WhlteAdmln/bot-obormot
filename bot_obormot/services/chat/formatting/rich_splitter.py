# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Splitting of a Markdown answer into rich messages at block boundaries."""

from collections.abc import Callable

from bot_obormot.services.chat.formatting.blocks import markdown_parser, segments

_PARSER = markdown_parser()
_FENCE_LINES = 2
_FENCE = "fence"


def _cut(line: str) -> list[str]:
    """Cut a *line* in two at the last space before its middle, if there is one."""
    middle = len(line) // 2
    space = line.rfind(" ", 0, middle)
    cut = space + 1 if space > 0 else middle
    return [line[:cut], line[cut:]]


def _split_lines(lines: list[str]) -> list[list[str]]:
    """Cut *lines* into two halves, or a single line at a space."""
    if len(lines) > 1:
        middle = len(lines) // 2
        return [lines[:middle], lines[middle:]]
    return [[half] for half in _cut(lines[0])]


def _closed_fence(segment: str, lines: list[str]) -> bool:
    """Return whether a *segment* is a fenced block with a closing fence."""
    tokens = _PARSER.parse(segment)
    closing = lines[-1].strip()
    return (
        len(lines) > _FENCE_LINES
        and tokens[0].type == _FENCE
        and set(closing) == {tokens[0].markup[0]}
        and len(closing) >= len(tokens[0].markup)
    )


def _halves(segment: str) -> list[str]:
    """Cut a *segment* that does not fit into two; a closed fence stays a fence.

    The newlines at the end of the *segment* stay at the end of the second half.
    """
    body = segment.rstrip("\n")
    tail = segment[len(body) :]
    lines = body.split("\n")
    if _closed_fence(segment, lines):
        first, second = (
            [lines[0], *part, lines[-1]] for part in _split_lines(lines[1:-1])
        )
    elif len(lines) > 1:
        first, second = _split_lines(lines)
    else:
        return _cut(segment)
    return ["\n".join(first) + "\n", "\n".join(second) + tail]


def _fitting(pending: list[str], fits: Callable[[str], bool]) -> int:
    """Return how many of the *pending* segments fit into one part."""
    low, high = 0, len(pending)
    while low < high:
        middle = (low + high + 1) // 2
        if fits("".join(pending[:middle]).strip()):
            low = middle
        else:
            high = middle - 1
    return low


def split_rich_message(text: str, fits: Callable[[str], bool]) -> list[str]:
    """Split *text* into parts that *fits* accepts, ending at block boundaries.

    A block that does not fit alone is cut in halves by lines, and a single
    line by words; a fenced code block is closed and reopened in every half.
    """
    text = text.replace("\r\n", "\n").strip()
    pending = segments(text) if text else []
    parts: list[str] = []
    while pending:
        count = _fitting(pending, fits)
        if count == 0 and len(pending[0]) > 1:
            pending[:1] = _halves(pending[0])
            continue
        count = max(count, 1)
        parts.append("".join(pending[:count]).strip())
        del pending[:count]
    return [part for part in parts if part]


__all__ = ["split_rich_message"]
