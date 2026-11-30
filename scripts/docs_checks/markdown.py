# Copyright (c) 2026 Nikolai Zelensky
"""Find Markdown documents and strip or extract their code."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

IGNORED_DIRECTORIES = frozenset(
    {".git", ".venv", "venv", "tmp", "dist", "build", "node_modules"}
)
FENCED_BLOCK_RE = re.compile(r"(?ms)^(`{3,}+|~{3,}+)[^\n]*\n(.*?)^\1[ \t]*$")
_BACKTICK_RUN_RE = re.compile(r"`+")
_ATX_HEADING_RE = re.compile(r"^ {0,3}+(#{1,6}+)([ \t]++)(.*)$")
_BLANKS = " \t"


def markdown_files(root: Path) -> list[Path]:
    """Return repository Markdown files outside generated directories."""
    return sorted(
        path
        for path in root.rglob("*.md")
        if not IGNORED_DIRECTORIES.intersection(path.relative_to(root).parts[:-1])
    )


def _without_inline_code(text: str) -> str:
    """Remove inline code spans and stray backtick runs in one pass.

    A run of backticks pairs with the next run when no line break lies between
    them; an unpaired run is removed when it has two or more backticks.
    """
    runs = [match.span() for match in _BACKTICK_RUN_RE.finditer(text)]
    pieces: list[str] = []
    position = 0
    index = 0

    while index < len(runs):
        start, end = runs[index]
        removed_end = end if end - start > 1 else None

        if index + 1 < len(runs) and text.find("\n", end, runs[index + 1][0]) < 0:
            removed_end = runs[index + 1][1]
            index += 1

        if removed_end is not None:
            pieces.append(text[position:start])
            position = removed_end

        index += 1

    pieces.append(text[position:])
    return "".join(pieces)


def without_code(text: str) -> str:
    """Remove fenced and inline code while preserving line positions."""
    text = FENCED_BLOCK_RE.sub(
        lambda match: "\n" * match.group(0).count("\n"),
        text,
    )
    return _without_inline_code(text)


def code_segments(text: str) -> list[str]:
    """Return fenced and inline code segments from Markdown."""
    blocks = list(FENCED_BLOCK_RE.finditer(text))
    segments = [match.group(2) for match in blocks]
    remainder = FENCED_BLOCK_RE.sub("", text)
    segments.extend(re.findall(r"`([^`\n]+)`", remainder))
    return segments


def atx_heading(line: str) -> tuple[int, str] | None:
    """Return the level and text of an ATX heading line, or ``None``.

    The text loses trailing blanks and a closing sequence of hashes but keeps
    at least one character, so ``"## ##"`` reads as the text ``"#"`` and a
    heading of blanks alone keeps its last blank.
    """
    match = _ATX_HEADING_RE.match(line)

    if match is None:
        return None

    hashes, blanks, content = match.groups()

    if not content:
        return (len(hashes), blanks[-1]) if len(blanks) > 1 else None

    text = content.rstrip(_BLANKS).rstrip("#").rstrip(_BLANKS)
    return len(hashes), text or content[0]


def display_path(path: Path, root: Path) -> str:
    """Return a project-relative path when possible."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()
