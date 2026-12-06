# Copyright (c) 2026 Nikolai Zelensky
"""Tests for finding Markdown documents and their code."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from scripts.docs_checks.markdown import (
    atx_heading,
    code_segments,
    display_path,
    markdown_files,
    without_code,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_lists_markdown_files_outside_ignored_directories(tmp_path: Path) -> None:
    kept = tmp_path / "docs" / "Notes-7.md"
    skipped = tmp_path / ".venv" / "lib" / "Vendored README.md"
    kept.parent.mkdir()
    skipped.parent.mkdir(parents=True)
    kept.write_text("# Заметки\n", encoding="utf-8")
    skipped.write_text("# Vendored\n", encoding="utf-8")
    expected = [kept]

    found = markdown_files(tmp_path)

    assert found == expected, "only files outside ignored directories are listed"


def test_removes_code_and_keeps_the_line_count() -> None:
    text = "Intro ½\n```sh\nrm -rf /tmp/x\n```\nend `[a](b.md)` tail"
    expected = "Intro ½\n\n\n\nend  tail"

    cleaned = without_code(text)

    assert cleaned == expected, "code is removed and line breaks are kept"


def test_extracts_fenced_and_inline_code_segments() -> None:
    text = "Run:\n~~~~\nmake  check\n~~~~\nthen `git status -s` or `ls`.\n"
    expected = ["make  check\n", "git status -s", "ls"]

    segments = code_segments(text)

    assert segments == expected, "fenced blocks come first, then inline code"


def test_shows_a_path_outside_the_root_as_it_is(tmp_path: Path) -> None:
    outside = tmp_path.parent / "elsewhere" / "Ü.md"
    expected = outside.as_posix()

    shown = display_path(outside, tmp_path)

    assert shown == expected, "a path outside the root is not made relative"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("## Setup guide ##  ", (2, "Setup guide")),
        ("   # Learn C#", (1, "Learn C")),
        ("###\tПлан ### b", (3, "План ### b")),
        ("#### ###", (4, "#")),
        ("##   ", (2, " ")),
    ],
)
def test_reads_the_level_and_text_of_a_heading(
    line: str, expected: tuple[int, str]
) -> None:
    heading = atx_heading(line)

    assert heading == expected, "the heading text drops the closing hashes"


@pytest.mark.parametrize("line", ["####### Seven", "#Tight", "    # Indented", "## "])
def test_rejects_a_line_that_is_not_a_heading(line: str) -> None:
    heading = atx_heading(line)

    assert heading is None, "a line that is not an ATX heading has no heading"


def test_removes_an_unclosed_backtick_run_and_keeps_a_lone_backtick() -> None:
    text = "Say ``` now\nand ` stays"
    expected = "Say  now\nand ` stays"

    cleaned = without_code(text)

    assert cleaned == expected, "only a run of two or more backticks is removed"


def test_does_not_close_a_block_at_a_shorter_fence() -> None:
    text = "````py\nx = 1\n```\n````\nafter"
    expected = ["x = 1\n```\n"]

    segments = code_segments(text)

    assert segments == expected, "a shorter fence must not close the block"


def test_removes_a_block_closed_by_a_longer_fence() -> None:
    text = "```\n[ghost](ghost.md)\n`````\nend"
    expected = "\n\n\nend"

    cleaned = without_code(text)

    assert cleaned == expected, "a longer closing fence must close the block"


def test_extracts_a_fenced_block_inside_a_list_item() -> None:
    text = "1. Lock:\n\n   ~~~sh\n   make lock\n   ~~~\n"
    expected = ["make lock\n"]

    segments = code_segments(text)

    assert segments == expected, "an indented fence in a list item must be code"
