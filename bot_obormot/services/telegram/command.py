# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tell bot commands from text that only starts with a slash."""

from aiogram.enums import MessageEntityType
from aiogram.types import Message


def is_command(message: Message) -> bool:
    """Return whether Telegram marked the start of the message as a bot command."""
    return any(
        entity.type == MessageEntityType.BOT_COMMAND and entity.offset == 0
        for entity in message.entities or ()
    )
