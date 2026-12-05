# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Telegram message formatting."""

from bot_obormot.services.chat.formatting.neutralizer import neutralize
from bot_obormot.services.chat.formatting.prepare import (
    RichPart,
    prepare_response,
)
from bot_obormot.services.chat.formatting.rich_splitter import split_rich_message
from bot_obormot.services.chat.formatting.text_splitter import split_plain_message

__all__ = [
    "RichPart",
    "neutralize",
    "prepare_response",
    "split_plain_message",
    "split_rich_message",
]
