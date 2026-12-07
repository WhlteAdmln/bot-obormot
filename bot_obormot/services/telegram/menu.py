# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Per-chat Telegram command menu that matches the role of the user."""

from typing import TYPE_CHECKING

from aiogram.types import BotCommand, BotCommandScopeChat

from bot_obormot.services.telegram import texts

if TYPE_CHECKING:
    from aiogram import Bot

_USER_COMMANDS = (
    ("start", texts.START_COMMAND_DESCRIPTION),
    ("history", texts.HISTORY_COMMAND_DESCRIPTION),
    ("history_limit", texts.HISTORY_LIMIT_COMMAND_DESCRIPTION),
    ("history_clear", texts.HISTORY_CLEAR_COMMAND_DESCRIPTION),
    ("forget_me", texts.FORGET_ME_COMMAND_DESCRIPTION),
    ("prompt", texts.PROMPT_COMMAND_DESCRIPTION),
    ("prompt_set", texts.PROMPT_SET_COMMAND_DESCRIPTION),
    ("prompt_reset", texts.PROMPT_RESET_COMMAND_DESCRIPTION),
    ("cancel", texts.CANCEL_COMMAND_DESCRIPTION),
)
_ADMIN_COMMANDS = (
    ("health", texts.HEALTH_COMMAND_DESCRIPTION),
    ("ban", texts.BAN_COMMAND_DESCRIPTION),
    ("unban", texts.UNBAN_COMMAND_DESCRIPTION),
)
_SUPERVISOR_COMMANDS = (
    ("admin", texts.ADMIN_COMMAND_DESCRIPTION),
    ("admins", texts.ADMINS_COMMAND_DESCRIPTION),
    ("admin_add", texts.ADMIN_ADD_COMMAND_DESCRIPTION),
    ("admin_remove", texts.ADMIN_REMOVE_COMMAND_DESCRIPTION),
)


def commands(*, is_admin: bool, is_supervisor: bool) -> list[BotCommand]:
    """Return the menu entries of a user with the given role."""
    return [
        BotCommand(command=command, description=description)
        for command, description in (
            _USER_COMMANDS
            + (_ADMIN_COMMANDS if is_admin else ())
            + (_SUPERVISOR_COMMANDS if is_supervisor else ())
        )
    ]


async def publish(
    bot: "Bot", chat_id: int, *, is_admin: bool, is_supervisor: bool
) -> None:
    """Replace the command menu of the private chat with the one of the role."""
    await bot.set_my_commands(
        commands=commands(is_admin=is_admin, is_supervisor=is_supervisor),
        scope=BotCommandScopeChat(chat_id=chat_id),
    )
