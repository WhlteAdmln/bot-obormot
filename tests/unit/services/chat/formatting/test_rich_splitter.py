# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the splitting of an answer into rich messages."""

from bot_obormot.services.chat.formatting.rich_splitter import split_rich_message


def test_keeps_an_answer_that_fits_in_one_part() -> None:
    text = "# План\n\nПервый шаг.\n\n- раз\n- два"
    expected = [text]
    assert split_rich_message(text, lambda _part: True) == expected, (
        "the answer was split"
    )


def test_returns_no_parts_for_blank_text() -> None:
    expected_empty: list[str] = []
    assert split_rich_message(" \n\t\n", lambda _part: True) == expected_empty, (
        "a blank answer produced parts"
    )


def test_splits_at_block_boundaries() -> None:
    text = "Абзац один.\n\nАбзац два.\n\nАбзац три."
    limit = 24
    expected = ["Абзац один.\n\nАбзац два.", "Абзац три."]
    parts = split_rich_message(text, lambda part: len(part) <= limit)
    assert parts == expected, "the parts do not end at block boundaries"


def test_reopens_a_fenced_block_in_every_part() -> None:
    code = "\n".join(f"v{index} = {index}" for index in range(9))
    limit = 60
    parts = split_rich_message(f"```py\n{code}\n```", lambda part: len(part) <= limit)
    unwrapped = [
        part
        for part in parts
        if not (part.startswith("```py\n") and part.endswith("\n```"))
    ]
    expected_empty: list[str] = []
    assert unwrapped == expected_empty, "a part lost the fence"


def test_keeps_a_fence_around_the_pieces_of_one_long_code_line() -> None:
    line = " ".join(["токен"] * 12)
    limit = 50
    parts = split_rich_message(f"~~~\n{line}\n~~~", lambda part: len(part) <= limit)
    unwrapped = [
        part
        for part in parts
        if not (part.startswith("~~~\n") and part.endswith("\n~~~"))
    ]
    expected_empty: list[str] = []
    assert unwrapped == expected_empty, "a piece of the long code line lost the fence"


def test_cuts_a_long_line_at_spaces() -> None:
    text = "слово " * 9
    limit = 20
    parts = split_rich_message(text, lambda part: len(part) <= limit)
    broken = [part for part in parts if part.replace("слово", "").strip()]
    expected_empty: list[str] = []
    assert broken == expected_empty, "a word was cut"


def test_cuts_a_long_word_within_the_limit() -> None:
    limit = 4
    parts = split_rich_message("ж" * 9, lambda part: len(part) <= limit)
    oversized = [part for part in parts if len(part) > limit]
    expected_empty: list[str] = []
    assert oversized == expected_empty, "a piece of the long word exceeds the limit"


def test_cut_word_pieces_join_back_to_the_word() -> None:
    text = "ё" * 11
    limit = 3
    parts = split_rich_message(text, lambda part: len(part) <= limit)
    assert "".join(parts) == text, "the pieces lost or changed letters"


def test_sends_a_single_character_that_never_fits() -> None:
    expected = ["щ"]
    assert split_rich_message("щ", lambda _part: False) == expected, (
        "the character was lost"
    )


def test_split_parts_keep_every_word() -> None:
    text = "\n\n".join(f"Абзац {index} с текстом." for index in range(40))
    limit = 100
    parts = split_rich_message(text, lambda part: len(part) <= limit)
    assert " ".join(" ".join(parts).split()) == " ".join(text.split()), (
        "the parts lost or changed text"
    )


def test_keeps_the_blank_line_after_a_split_block() -> None:
    code = "\n".join(f"q{index}" for index in range(6))
    text = f"```\n{code}\n```\n\nПосле кода."
    limit = 24
    expected = "После кода."
    parts = split_rich_message(text, lambda part: len(part) <= limit)
    assert parts[-1] == expected, "the text after the block joined the code part"
