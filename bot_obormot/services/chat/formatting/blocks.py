# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Blocks of a Markdown answer as Telegram rich messages see them."""

from markdown_it import MarkdownIt

_TABLE_PARTS = frozenset(
    {"thead_open", "tbody_open", "tr_close", "th_open", "td_open", "inline"}
)


def markdown_parser(kind: type[MarkdownIt] = MarkdownIt) -> MarkdownIt:
    """Return a CommonMark parser with the GitHub tables and strikethrough."""
    return kind("commonmark", {"maxNesting": 100}).enable(["table", "strikethrough"])


_PARSER = markdown_parser()


def segments(text: str) -> list[str]:
    """Split *text* before every top-level block; the parts join back to *text*.

    Blank lines and link reference definitions stay with the block before them.
    """
    lines = text.splitlines(keepends=True)
    starts = sorted(
        {0}
        | {
            token.map[0]
            for token in _PARSER.parse(text)
            if token.level == 0 and token.map is not None
        }
    )
    ends = [*starts[1:], len(lines)]
    return ["".join(lines[start:end]) for start, end in zip(starts, ends, strict=True)]


def count_blocks(text: str) -> int:
    """Return how many blocks, nested ones included, *text* has at most."""
    return sum(
        1
        for token in _PARSER.parse(text)
        if token.nesting >= 0 and token.type not in _TABLE_PARTS
    )


__all__ = ["count_blocks", "markdown_parser", "segments"]
