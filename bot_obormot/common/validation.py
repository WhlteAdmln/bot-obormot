# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Validation of user-provided text."""

from bot_obormot.common.texts import INPUT_TOO_LONG_MESSAGE
from bot_obormot.errors import InputTooLongError

MAX_INPUT_TEXT_LENGTH = 12288
MAX_TELEGRAM_ID = 2**63 - 1


def validate_input_text(text: str) -> None:
    """Validate the maximum length of user-provided text."""
    if len(text) > MAX_INPUT_TEXT_LENGTH:
        msg = INPUT_TOO_LONG_MESSAGE.format(max_length=MAX_INPUT_TEXT_LENGTH)
        raise InputTooLongError(msg)


def parse_telegram_id(text: str) -> int:
    """Parse an integer ID that fits the signed 64-bit range stored by SQLite.

    Raises ValueError like int() for a non-integer and for a value above the range.
    """
    user_id = int(text)
    if user_id > MAX_TELEGRAM_ID:
        msg = f"Telegram ID is above {MAX_TELEGRAM_ID}: {user_id}"
        raise ValueError(msg)
    return user_id
