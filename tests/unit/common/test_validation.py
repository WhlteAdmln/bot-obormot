# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for common validation."""

import pytest

from bot_obormot.common.validation import (
    MAX_INPUT_TEXT_LENGTH,
    MAX_TELEGRAM_ID,
    parse_telegram_id,
    validate_input_text,
)
from bot_obormot.errors import InputTooLongError


def _rejection(text: str) -> str:
    try:
        validate_input_text(text)
    except InputTooLongError as error:
        return str(error)
    return ""


def _parsed_id(text: str) -> int | None:
    try:
        return parse_telegram_id(text)
    except ValueError:
        return None


@pytest.mark.parametrize(
    "text",
    [
        "А" * (MAX_INPUT_TEXT_LENGTH - 1),
        "Я" * MAX_INPUT_TEXT_LENGTH,
        "",
        "Привет! Как дела?",
        "Строка\n" * 100,
        "😀" * MAX_INPUT_TEXT_LENGTH,
        "\x00\u202e\r\n" * (MAX_INPUT_TEXT_LENGTH // 4),
    ],
    ids=[
        "below-limit",
        "at-limit",
        "empty",
        "short",
        "multiline",
        "astral-at-limit",
        "control-characters-at-limit",
    ],
)
def test_accepts_text_up_to_the_limit(text: str) -> None:
    expected = ""
    assert _rejection(text) == expected, "text within the limit must be accepted"


@pytest.mark.parametrize(
    "text",
    [
        "А" * (MAX_INPUT_TEXT_LENGTH + 1),
        "\n" * (MAX_INPUT_TEXT_LENGTH + 1),
        "x" * (MAX_INPUT_TEXT_LENGTH * 50),
    ],
    ids=["one-over", "line-breaks-over", "far-over"],
)
def test_rejects_text_over_the_limit(text: str) -> None:
    expected = f"Сообщение слишком длинное (максимум {MAX_INPUT_TEXT_LENGTH} символов)."
    assert _rejection(text) == expected, "text over the limit must be rejected"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("9223372036854775807", MAX_TELEGRAM_ID),
        (" 7341029 ", 7341029),
        ("-1002003004005", -1002003004005),
        ("0", 0),
    ],
    ids=["at-limit", "padded", "negative", "zero"],
)
def test_parses_telegram_ids_within_the_signed_64_bit_range(
    text: str,
    expected: int,
) -> None:
    assert parse_telegram_id(text) == expected, "an ID within the range was changed"


@pytest.mark.parametrize(
    "text",
    ["9223372036854775808", "99999999999999999999", "4.2", "абв", ""],
    ids=["one-over", "far-over", "fraction", "letters", "empty"],
)
def test_rejects_telegram_ids_that_are_not_64_bit_integers(text: str) -> None:
    assert _parsed_id(text) is None, "an invalid ID was not rejected"
