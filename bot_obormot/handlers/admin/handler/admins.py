# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Supervisor commands that show and manage the administrators."""

import logging
from typing import TYPE_CHECKING, cast

from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandObject
from aiogram.types import Message, ReplyKeyboardRemove, SharedUser, UsersShared

from bot_obormot.common.validation import parse_telegram_id
from bot_obormot.handlers.admin import texts
from bot_obormot.handlers.admin.handler import picker
from bot_obormot.handlers.admin.handler.access import audit_denied, is_supervisor
from bot_obormot.services.audit import audit
from bot_obormot.services.database import AdminAddition, Database
from bot_obormot.services.telegram import menu
from bot_obormot.settings import Settings

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger("bot_obormot.handlers.admin.handler.admins")


async def cmd_admin(
    message: Message,
    settings: Settings,
    database: Database,
) -> None:
    """Shows the admin panel summary to the supervisor."""
    if not is_supervisor(message, settings):
        audit_denied(message)
        await message.answer(texts.ACCESS_DENIED)
        return

    admin_ids = await database.get_admin_ids()

    await message.answer(
        texts.ADMIN_PANEL_TITLE
        + f"👑 Supervisor ID: {settings.SUPERVISOR_ID}\n"
        + texts.ADMIN_PANEL_ADMIN_COUNT.format(count=len(admin_ids))
        + texts.ADMIN_PANEL_ALLOWLIST_COUNT.format(count=len(settings.ALLOWED_USERS))
        + texts.ADMIN_PANEL_COMMANDS_TITLE
        + texts.ADMIN_PANEL_ADMINS_COMMAND
        + texts.ADMIN_PANEL_ADMIN_ADD_COMMAND
        + texts.ADMIN_PANEL_ADMIN_REMOVE_COMMAND
    )


async def cmd_admins(
    message: Message,
    settings: Settings,
    database: Database,
) -> None:
    """Lists the supervisor and regular administrators."""
    if not is_supervisor(message, settings):
        audit_denied(message)
        await message.answer(texts.ACCESS_DENIED)
        return

    admin_ids = sorted(await database.get_admin_ids())

    text = texts.ADMIN_LIST_TITLE.format(supervisor_id=settings.SUPERVISOR_ID)

    if admin_ids:
        text += texts.ADMIN_LIST_REGULAR_TITLE
        text += "\n".join(f"• {user_id}" for user_id in admin_ids)
    else:
        text += texts.ADMIN_LIST_EMPTY

    await message.answer(text)


async def cmd_admin_add(
    message: Message,
    command: CommandObject,
    settings: Settings,
    database: Database,
) -> None:
    """Adds an administrator by Telegram ID (supervisor only)."""
    if not is_supervisor(message, settings) or message.from_user is None:
        audit_denied(message)
        await message.answer(texts.ACCESS_DENIED)
        return

    user_id = _parse_admin_id(command, "admin_add")
    if isinstance(user_id, str):
        await message.answer(
            user_id,
            reply_markup=picker.markup(command.args, picker.UserRequest.ADMIN_ADD),
        )
        return

    await message.answer(
        await _add_admin(
            message,
            SharedUser(user_id=user_id),
            message.from_user.id,
            settings,
            database,
        )
    )


async def shared_admin_add(
    message: Message,
    shared: UsersShared,
    settings: Settings,
    database: Database,
) -> None:
    """Adds the user that the supervisor chose with the keyboard button."""
    if not is_supervisor(message, settings) or message.from_user is None:
        audit_denied(message)
        await message.answer(texts.ACCESS_DENIED, reply_markup=ReplyKeyboardRemove())
        return

    await message.answer(
        await _add_admin(
            message,
            shared.users[0],
            message.from_user.id,
            settings,
            database,
        ),
        reply_markup=ReplyKeyboardRemove(),
    )


def _parse_admin_id(command: CommandObject, command_name: str) -> int | str:
    """Return the positive Telegram ID from the arguments or the error text."""
    argument = (command.args or "").strip()
    if not argument:
        return texts.ADMIN_ID_PROMPT.format(command=command_name)

    try:
        user_id = parse_telegram_id(argument)
    except ValueError:
        return texts.TELEGRAM_ID_INTEGER_REQUIRED

    return user_id if user_id > 0 else texts.TELEGRAM_ID_POSITIVE_REQUIRED


async def _add_admin(
    message: Message,
    user: SharedUser,
    actor_id: int,
    settings: Settings,
    database: Database,
) -> str:
    """Add a Telegram user as an administrator and return the report."""
    if user.user_id == settings.SUPERVISOR_ID:
        return texts.ALREADY_SUPERVISOR

    addition = await database.add_admin(user.user_id)
    if addition is AdminAddition.BLOCKED:
        return texts.ADMIN_TARGET_BLOCKED.format(
            user=picker.label(user), user_id=user.user_id
        )

    added = addition is AdminAddition.ADDED
    audit(
        "admin_add",
        actor_id,
        user.user_id,
        "added" if added else "already",
    )

    if added:
        await _refresh_menu(message, user.user_id, is_admin=True)
    return (texts.ADMIN_ADDED if added else texts.ADMIN_ALREADY_EXISTS).format(
        user=picker.label(user)
    )


async def cmd_admin_remove(
    message: Message,
    command: CommandObject,
    settings: Settings,
    database: Database,
) -> None:
    """Removes an administrator by Telegram ID (supervisor only)."""
    if not is_supervisor(message, settings) or message.from_user is None:
        audit_denied(message)
        await message.answer(texts.ACCESS_DENIED)
        return

    user_id = _parse_admin_id(command, "admin_remove")
    if isinstance(user_id, str):
        await message.answer(user_id)
        return

    if user_id == settings.SUPERVISOR_ID:
        await message.answer(texts.SUPERVISOR_CANNOT_BE_REMOVED)
        return

    removed = await database.remove_admin(user_id)
    audit(
        "admin_remove",
        message.from_user.id,
        user_id,
        "removed" if removed else "not_found",
    )

    if removed:
        await _refresh_menu(message, user_id, is_admin=False)
        await message.answer(texts.ADMIN_REMOVED.format(user_id=user_id))
    else:
        await message.answer(texts.ADMIN_NOT_FOUND.format(user_id=user_id))


async def _refresh_menu(message: Message, user_id: int, *, is_admin: bool) -> None:
    """Show the changed administrator the menu of the new role, if Telegram can."""
    try:
        await menu.publish(
            cast("Bot", message.bot), user_id, is_admin=is_admin, is_supervisor=False
        )
    except TelegramAPIError:
        logger.warning(
            "Could not update the command menu of user %s", user_id, exc_info=True
        )
