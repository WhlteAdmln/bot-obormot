# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the preparation of an answer as rich messages."""

from bot_obormot.services.chat.formatting.blocks import count_blocks
from bot_obormot.services.chat.formatting.prepare import (
    MAX_RICH_MESSAGE_BLOCKS,
    MAX_RICH_MESSAGE_LENGTH,
    RichPart,
    prepare_response,
)


def test_prepares_one_part_with_neutralized_markdown() -> None:
    text = "**Итог**: ![график](https://e.org/g.png)"
    expected = [
        RichPart(markdown="**Итог**: &#33;[график](https://e.org/g.png)", text=text)
    ]
    assert prepare_response(text) == expected, "the part is wrong"


def test_returns_no_parts_for_an_empty_answer() -> None:
    expected_empty: list[RichPart] = []
    assert prepare_response("\n \n") == expected_empty, "an empty answer produced parts"


def test_keeps_a_long_answer_in_one_part() -> None:
    text = "Предложение номер семь. " * 1300
    expected_count = 1
    assert len(prepare_response(text)) == expected_count, "the answer was split early"


def test_splits_an_answer_over_the_length_limit() -> None:
    text = "\n\n".join(["Абзац текста для проверки длинного ответа. " * 3] * 300)
    expected_count = 2
    assert len(prepare_response(text)) == expected_count, "the answer was not split"


def test_keeps_every_part_within_the_length_limit() -> None:
    text = "![x](https://e.org/i.png) " * 6000
    lengths = [len(part.markdown) for part in prepare_response(text)]
    assert max(lengths) <= MAX_RICH_MESSAGE_LENGTH, "a part exceeds the length limit"


def test_keeps_every_part_within_the_block_limit() -> None:
    text = "\n".join(f"- пункт {index}" for index in range(600))
    counts = [count_blocks(part.markdown) for part in prepare_response(text)]
    assert max(counts) <= MAX_RICH_MESSAGE_BLOCKS, "a part exceeds the block limit"


def test_keeps_the_original_text_for_the_fallback() -> None:
    text = "\n".join(f"- [ссылка](tel:{index})" for index in range(600))
    joined = "\n".join(part.text for part in prepare_response(text))
    assert joined == text, "the original text was not kept"
