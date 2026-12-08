# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Deletion of Telegram messages in batches."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from aiogram.exceptions import TelegramAPIError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aiogram import Bot

logger = logging.getLogger("bot_obormot.services.telegram")

BATCH_SIZE = 100


async def delete_messages(bot: Bot, chat: int, messages: Mapping[int, str]) -> None:
    """Delete the messages of a chat, given by ID with a description for the log.

    Every batch of up to 100 messages takes one deleteMessages request. If Telegram
    rejects a batch, its messages are deleted one by one, so a message that cannot
    be deleted does not keep the others, and every failure is logged.
    """
    ids = list(messages)
    for start in range(0, len(ids), BATCH_SIZE):
        batch = ids[start : start + BATCH_SIZE]
        try:
            await bot.delete_messages(chat_id=chat, message_ids=batch)
        except TelegramAPIError:
            logger.debug(
                "Telegram rejected deleting %d messages in chat %s at once",
                len(batch),
                chat,
                exc_info=True,
            )
            for message in batch:
                await _delete_message(bot, chat, message, messages[message])


async def _delete_message(bot: Bot, chat: int, message: int, description: str) -> None:
    """Delete one message of a chat and log a failure with its description."""
    try:
        await bot.delete_message(chat_id=chat, message_id=message)
    except TelegramAPIError:
        logger.warning(
            "Failed to delete %s %s in chat %s",
            description,
            message,
            chat,
            exc_info=True,
        )
