# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Log an error that a message handler let through and tell the user about it."""

import logging

from aiogram import F, Router
from aiogram.types import ErrorEvent, Message

from bot_obormot.services.chat.errors import texts
from bot_obormot.services.chat.reporting import report_error

logger = logging.getLogger("bot_obormot.handlers.errors")


async def handle_error(event: ErrorEvent, message: Message) -> None:
    """Log the failure of a message update and answer with its error text."""
    logger.error(
        "Could not process update %s in chat_id=%s",
        event.update.update_id,
        message.chat.id,
        exc_info=event.exception,
    )
    await report_error(message, None, texts.user_text(event.exception))


def create_router() -> Router:
    """Build a router with the error handler for message updates."""
    router = Router()
    router.errors.register(handle_error, F.update.message.as_("message"))
    return router
