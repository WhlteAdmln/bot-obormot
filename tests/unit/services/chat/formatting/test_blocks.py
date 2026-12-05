# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the blocks of a Markdown answer."""

from bot_obormot.services.chat.formatting.blocks import (
    count_blocks,
    markdown_parser,
    segments,
)


def test_segments_join_back_to_the_text() -> None:
    text = "# Отчёт\n\nПервый абзац.\n\n[r7]: https://ex.org/a\n\n- пункт\n- ещё"
    assert "".join(segments(text)) == text, "the segments lost or changed text"


def test_segments_start_before_every_top_level_block() -> None:
    text = "Вступление\n\n> цитата\n\n```sh\nls -la\n```\nхвост"
    expected = ["Вступление\n\n", "> цитата\n\n", "```sh\nls -la\n```\n", "хвост"]
    assert segments(text) == expected, "the segments do not start at the blocks"


def test_segments_keep_a_reference_definition_with_the_block_before_it() -> None:
    text = "См. [док][d].\n\n[d]: https://docs.example.net/x\n\nИтог"
    expected = ["См. [док][d].\n\n[d]: https://docs.example.net/x\n\n", "Итог"]
    assert segments(text) == expected, "the reference definition moved"


def test_segments_keep_a_nested_list_in_one_segment() -> None:
    text = "- верх\n  - низ\n  - дно\n- снова"
    expected = [text]
    assert segments(text) == expected, "the nested list was split"


def test_counts_every_list_item_and_its_paragraph() -> None:
    text = "- a1\n- b2\n- c3"
    expected = 7
    assert count_blocks(text) == expected, "the list blocks are counted wrongly"


def test_counts_table_rows_without_cells() -> None:
    text = "| к | з |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |"
    expected = 4
    assert count_blocks(text) == expected, "the table blocks are counted wrongly"


def test_counts_a_fenced_block_as_one_block() -> None:
    text = "```py\nx = 1\n\ny = 2\n```"
    expected = 1
    assert count_blocks(text) == expected, "the fenced block is not one block"


def test_parser_reads_github_tables() -> None:
    text = "| a | b |\n|---|---|\n| 5 | 6 |"
    expected = "table_open"
    assert markdown_parser().parse(text)[0].type == expected, "tables are not read"


def test_parser_reads_strikethrough() -> None:
    text = "~~старое~~ новое"
    rendered = markdown_parser().renderInline(text)
    assert rendered.startswith("<s>"), "strikethrough is not read"
