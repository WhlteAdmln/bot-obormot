# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for Markdown block parsing."""

import pytest

from bot_obormot.services.chat.formatting.markdown_v2.blocks import next_block


def test_renders_heading_and_returns_next_line_index() -> None:
    lines = ["## План на 2027", "текст"]
    expected = ("*План на 2027*", 1)

    assert next_block(lines, 0) == expected, "heading block is wrong"


def test_renders_task_list_items_with_check_marks() -> None:
    lines = ["- [x] сделано", "- [ ] осталось"]
    expected = ("☑ сделано\n☐ осталось", 2)

    assert next_block(lines, 0) == expected, "task list is wrong"


def test_stops_paragraph_before_quote() -> None:
    lines = ["первая строка", "вторая", "> цитата"]
    expected = ("первая строка\nвторая", 2)

    assert next_block(lines, 0) == expected, "paragraph swallowed the quote"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        pytest.param("## Итоги квартала ##", ("*Итоги квартала*", 1), id="closing"),
        pytest.param("### Язык C#", ("*Язык C\\#*", 1), id="hash-in-word"),
        pytest.param("#\tШаг 7 \t#  ", ("*Шаг 7*", 1), id="tabs"),
        pytest.param("# #", ("*\\#*", 1), id="only-hash"),
    ],
)
def test_strips_only_a_separated_closing_sequence_from_headings(
    line: str, expected: tuple[str, int]
) -> None:
    lines = [line, "хвост"]

    assert next_block(lines, 0) == expected, "heading title is wrong"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        pytest.param(
            "  ~~~~kotlin --release",
            ("```kotlin\nхвост\n```", 2),
            id="tilde-language",
        ),
        pytest.param(
            "``` rust,ignore x",
            ("```\nхвост\n```", 2),
            id="invalid-language",
        ),
    ],
)
def test_reads_fence_language_from_the_first_word(
    line: str, expected: tuple[str, int]
) -> None:
    lines = [line, "хвост"]

    assert next_block(lines, 0) == expected, "fenced code block is wrong"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        pytest.param("-\t\tпункт", ("• пункт", 1), id="bullet"),
        pytest.param("12)  двенадцатый", ("12\\) двенадцатый", 1), id="numbered"),
        pytest.param("* [X]\tготово", ("☑ готово", 1), id="task"),
        pytest.param(">цитата", (">цитата", 1), id="quote"),
        pytest.param("   > отступ", (">отступ", 1), id="indented-quote"),
        pytest.param("***", ("──────────", 1), id="rule"),
        pytest.param("| a | b |", ("```\n| a | b |\n```", 1), id="table"),
    ],
)
def test_recognizes_block_markers(line: str, expected: tuple[str, int]) -> None:
    lines = [line, "хвост"]

    assert next_block(lines, 0) == expected, "block marker was not recognized"
