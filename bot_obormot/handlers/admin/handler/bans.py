# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Commands that ban and unban users."""

from aiogram.filters import CommandObject
from aiogram.types import Message, ReplyKeyboardRemove, SharedUser, UsersShared

from bot_obormot.common.validation import parse_telegram_id
from bot_obormot.handlers.admin import texts
from bot_obormot.handlers.admin.handler import picker
from bot_obormot.handlers.admin.handler.access import (
    audit_denied,
    is_admin_or_supervisor,
)
from bot_obormot.services.audit import audit
from bot_obormot.services.database import Database, UserBlock
from bot_obormot.settings import Settings


def _parse_target_id(command: CommandObject) -> int | None:
    try:
        target_id = parse_telegram_id((command.args or "").strip())
    except ValueError:
        return None
    return target_id if target_id > 0 else None


async def cmd_ban(
    message: Message,
    command: CommandObject,
    settings: Settings,
    database: Database,
) -> None:
    """Ban a user until a separate /unban command is issued."""
    if message.from_user is None:
        return

    actor_id = message.from_user.id
    if not await is_admin_or_supervisor(actor_id, settings, database):
        audit_denied(message)
        await message.answer(texts.ACCESS_DENIED)
        return

    target_id = _parse_target_id(command)
    if target_id is None:
        await message.answer(
            texts.TARGET_ID_PROMPT.format(command="ban"),
            reply_markup=picker.markup(command.args, picker.UserRequest.BAN),
        )
        return

    await message.answer(
        await _block_target(actor_id, SharedUser(user_id=target_id), settings, database)
    )


async def shared_ban(
    message: Message,
    shared: UsersShared,
    settings: Settings,
    database: Database,
) -> None:
    """Ban the user that an administrator chose with the keyboard button."""
    if message.from_user is None:
        return

    actor_id = message.from_user.id
    if not await is_admin_or_supervisor(actor_id, settings, database):
        audit_denied(message)
        await message.answer(texts.ACCESS_DENIED, reply_markup=ReplyKeyboardRemove())
        return

    await message.answer(
        await _block_target(
            actor_id,
            shared.users[0],
            settings,
            database,
        ),
        reply_markup=ReplyKeyboardRemove(),
    )


async def _block_target(
    actor_id: int,
    user: SharedUser,
    settings: Settings,
    database: Database,
) -> str:
    """Block a Telegram user unless it is protected and return the report."""
    if user.user_id == settings.SUPERVISOR_ID:
        return texts.BAN_PROTECTED_TARGET

    block = await database.block_user(user.user_id)
    if block is UserBlock.PROTECTED:
        return texts.BAN_PROTECTED_TARGET

    changed = block is UserBlock.BLOCKED
    audit("ban", actor_id, user.user_id, "blocked" if changed else "already")
    return (texts.USER_BANNED if changed else texts.USER_ALREADY_BANNED).format(
        user=picker.label(user)
    )


async def cmd_unban(
    message: Message,
    command: CommandObject,
    settings: Settings,
    database: Database,
) -> None:
    """Remove a user's ban."""
    if message.from_user is None:
        return

    actor_id = message.from_user.id
    if not await is_admin_or_supervisor(actor_id, settings, database):
        audit_denied(message)
        await message.answer(texts.ACCESS_DENIED)
        return

    target_id = _parse_target_id(command)
    if target_id is None:
        await message.answer(texts.TARGET_ID_PROMPT.format(command="unban"))
        return

    changed = await database.unblock_user(target_id)
    audit("unban", actor_id, target_id, "unblocked" if changed else "not_found")
    await message.answer(
        texts.USER_UNBANNED.format(target_id=target_id)
        if changed
        else texts.USER_NOT_BANNED.format(target_id=target_id)
    )
