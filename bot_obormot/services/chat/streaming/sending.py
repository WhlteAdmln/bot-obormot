# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Send rich messages with the plain-text fallback."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, TypedDict

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InputRichMessage

from bot_obormot.services.chat.formatting import split_plain_message

if TYPE_CHECKING:
    from aiogram.types import Message, ReplyParameters

    from bot_obormot.services.chat.formatting import RichPart
    from bot_obormot.services.chat.reply import ReplyTarget

logger = logging.getLogger("bot_obormot.handlers.chat")


class AnswerOptions(TypedDict, total=False):
    """Optional keyword arguments of ``Message.answer`` and ``answer_rich``.

    A key is left out instead of set to None, so an answer without a reply
    target is an ordinary message.
    """

    reply_parameters: ReplyParameters


def _reply(reply_to: ReplyTarget | None) -> AnswerOptions:
    """Return the reply keyword arguments for *reply_to*, if it has a message."""
    reply_parameters = reply_to.parameters() if reply_to is not None else None
    return {} if reply_parameters is None else {"reply_parameters": reply_parameters}


async def answer_plain(
    message: Message, pieces: list[str], reply_to: ReplyTarget | None
) -> None:
    """Send *pieces* without formatting; only the first one is a reply."""
    for number, piece in enumerate(pieces):
        await message.answer(piece, **_reply(reply_to if number == 0 else None))


async def send_part(
    message: Message,
    part: RichPart,
    *,
    max_length: int,
    reply_to: ReplyTarget | None = None,
) -> None:
    """Send one rich message; send its original text once more on a rejection.

    The fallback is plain text split at *max_length* with the same reply target.
    """
    try:
        await message.answer_rich(
            InputRichMessage(markdown=part.markdown), **_reply(reply_to)
        )
    except TelegramBadRequest as error:
        logger.warning(
            "Telegram rejected a rich message, sending plain text: %s", error
        )
    else:
        return
    try:
        await answer_plain(
            message, split_plain_message(part.text, max_length), reply_to
        )
    except Exception:
        logger.exception(
            "Plain-text retry failed after Telegram rejected a rich message"
        )
        raise


__all__ = [
    "AnswerOptions",
    "answer_plain",
    "send_part",
]
