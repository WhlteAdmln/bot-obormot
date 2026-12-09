# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Input message preparation service for the chat pipeline."""

from __future__ import annotations

from typing import TYPE_CHECKING

from bot_obormot.services.chat.input.inspection import (
    inspect_message as _inspect_message,
)
from bot_obormot.services.chat.input.models import MessageInfo, PreparedMessage
from bot_obormot.services.chat.input.prepare import (
    logger,
    prepare_album,
    prepare_message,
)

if TYPE_CHECKING:
    from aiogram.types import Message

    from bot_obormot.services.telegram.limit import FileLimit


def inspect_message(message: Message, *, limit: FileLimit) -> MessageInfo:
    """Public message inspection function without the content getter seams."""
    return _inspect_message(message, limit=limit)


__all__ = [
    "MessageInfo",
    "PreparedMessage",
    "inspect_message",
    "logger",
    "prepare_album",
    "prepare_message",
]
