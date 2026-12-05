# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Keep the bot out of groups, since history and prompts belong to one user."""

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

logger = logging.getLogger("bot_obormot.main")


async def forbid_groups(bot: Bot) -> None:
    """Turn off adding the bot to groups, warning when Telegram fails."""
    try:
        await _switch_off(bot)
    except TelegramAPIError as error:
        logger.warning("Could not turn off adding the bot to groups: %s", error)


async def _switch_off(bot: Bot) -> None:
    """Turn off adding the bot to groups when Telegram reports it as allowed."""
    if (await bot.get_me()).can_join_groups:
        await bot.set_my_settings(can_join_groups=False)
        logger.info("Adding the bot to groups is turned off")
