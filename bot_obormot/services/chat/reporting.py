# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Safe reporting of errors to the user."""

import logging

from aiogram.types import Message

logger = logging.getLogger("bot_obormot.services.chat.reporting")


async def report_error(message: Message, text: str) -> None:
    """Send the error text as a new message and log a failure to send it."""
    try:
        await message.answer(text)
    except Exception:
        logger.exception("Could not send error message")
