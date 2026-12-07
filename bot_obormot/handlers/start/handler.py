# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Handler of the /start command."""

import logging
from typing import TYPE_CHECKING, cast

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot_obormot.fsm.prompt_dialog import PromptDialog
from bot_obormot.fsm.temporary_messages import TemporaryMessages
from bot_obormot.handlers.start import texts
from bot_obormot.services.capabilities import Capabilities
from bot_obormot.services.chat.pipeline import MAX_CONTEXT_EXCHANGES
from bot_obormot.services.database import Database
from bot_obormot.services.telegram import menu
from bot_obormot.settings import Settings

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger("bot_obormot.handlers.start")


async def _is_admin(user_id: int, settings: Settings, database: Database) -> bool:
    """Return whether the user may see administrative features."""
    # The supervisor always has access to administrative features.
    if user_id == settings.SUPERVISOR_ID:
        return True

    # Check regular administrators against SQLite.
    try:
        admin_ids = await database.get_admin_ids()
    except Exception:
        logger.exception("Could not load administrators for the /start menu")
        return False
    return user_id in admin_ids


def _build_capabilities_text(capabilities: Capabilities) -> str:
    """List what the bot can handle with the enabled capabilities."""
    lines = (
        (True, texts.CHAT_CAPABILITY),
        (capabilities.audio, texts.AUDIO_CAPABILITY),
        (True, texts.IMAGE_CAPABILITY),
        (capabilities.video, texts.VIDEO_CAPABILITY),
        (capabilities.video, texts.ANIMATION_CAPABILITY),
        (capabilities.animated_stickers, texts.ANIMATED_STICKER_CAPABILITY),
        (capabilities.documents, texts.DOCUMENT_CAPABILITY),
        (capabilities.documents, texts.SCAN_CAPABILITY),
    )
    return (
        texts.CAPABILITIES_TITLE
        + "".join(line for enabled, line in lines if enabled)
        + texts.CAPABILITIES_ENDING
    )


def _build_admin_help(settings: Settings) -> str:
    """Compose the administrator help with the reachable history limit."""
    note = (
        texts.CONTEXT_LIMIT_NOTE.format(max_context_exchanges=MAX_CONTEXT_EXCHANGES)
        if settings.MAX_HISTORY_EXCHANGES > MAX_CONTEXT_EXCHANGES
        else ""
    )
    return texts.ADMIN_HELP_MESSAGE.format(
        max_history_exchanges=settings.MAX_HISTORY_EXCHANGES,
        context_note=note,
    )


def _build_welcome_text(
    settings: Settings,
    capabilities: Capabilities,
    *,
    is_admin: bool,
    is_supervisor: bool,
) -> str:
    """Compose the welcome message for the user's role."""
    text = texts.WELCOME_MESSAGE

    if is_admin:
        text += _build_admin_help(settings)

    # Only the supervisor can see administrator management commands.
    if is_supervisor:
        text += texts.SUPERVISOR_HELP_MESSAGE

    return text + _build_capabilities_text(capabilities)


async def cmd_start(
    message: Message,
    state: FSMContext,
    settings: Settings,
    database: Database,
    capabilities: Capabilities,
) -> None:
    """Registers the command menu for the user and sends the welcome message."""
    if message.from_user is None:
        return

    user_id = message.from_user.id
    is_supervisor = user_id == settings.SUPERVISOR_ID
    is_admin = await _is_admin(user_id, settings, database)

    await menu.publish(
        cast("Bot", message.bot),
        message.chat.id,
        is_admin=is_admin,
        is_supervisor=is_supervisor,
    )

    text = _build_welcome_text(
        settings, capabilities, is_admin=is_admin, is_supervisor=is_supervisor
    )
    await PromptDialog(state, message).close()
    response = await message.answer(text)
    await TemporaryMessages(state).add(response.message_id)


def create_router() -> Router:
    """Build a router with the /start command."""
    router = Router()
    router.message.register(cmd_start, Command("start"))
    return router
