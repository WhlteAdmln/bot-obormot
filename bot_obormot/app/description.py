# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Describe the bot in Telegram by the capabilities it has enabled."""

import logging
from collections.abc import Awaitable, Callable

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from bot_obormot.errors import DatabaseError
from bot_obormot.services.capabilities import Capabilities
from bot_obormot.services.database import Database
from bot_obormot.services.telegram import description

logger = logging.getLogger("bot_obormot.main")

_Reader = Callable[[Bot], Awaitable[str]]
_Writer = Callable[[Bot, str], Awaitable[object]]


async def describe_bot(
    bot: Bot, database: Database, capabilities: Capabilities
) -> None:
    """Set both descriptions, keeping a text the owner wrote and warning on errors."""
    fields: tuple[tuple[str, str, _Reader, _Writer], ...] = (
        ("description", description.text(capabilities), _read_text, _write_text),
        (
            "short description",
            description.summary(capabilities),
            _read_summary,
            _write_summary,
        ),
    )
    for kind, text, read, write in fields:
        try:
            await _replace(bot, database, (kind, text), read, write)
        except (TelegramAPIError, DatabaseError) as error:
            logger.warning("Could not set the %s of the bot: %s", kind, error)


async def _replace(
    bot: Bot,
    database: Database,
    field: tuple[str, str],
    read: _Reader,
    write: _Writer,
) -> None:
    """Set the text unless the current one is neither empty nor the bot's own."""
    kind, text = field
    current = await read(bot)
    if current not in (text, "", await database.get_bot_text(kind)):
        logger.info("Kept the %s of the bot, which differs from the text it set", kind)
        return
    if current != text:
        await write(bot, text)
        logger.info("The %s of the bot is set", kind)
    await database.set_bot_text(kind, text)


async def _read_text(bot: Bot) -> str:
    """Return the current description of the bot."""
    return (await bot.get_my_description()).description


async def _write_text(bot: Bot, text: str) -> bool:
    """Set the description of the bot."""
    return await bot.set_my_description(description=text)


async def _read_summary(bot: Bot) -> str:
    """Return the current short description of the bot."""
    return (await bot.get_my_short_description()).short_description


async def _write_summary(bot: Bot, text: str) -> bool:
    """Set the short description of the bot."""
    return await bot.set_my_short_description(short_description=text)
