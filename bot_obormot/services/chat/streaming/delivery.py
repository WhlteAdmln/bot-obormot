# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Final delivery of the complete response to the Telegram user."""

from collections.abc import Callable
from dataclasses import dataclass

from aiogram.types import Message

from bot_obormot.services.chat.formatting import RichPart, prepare_response
from bot_obormot.services.chat.reply import ReplyTarget
from bot_obormot.services.chat.streaming.sending import send_part
from bot_obormot.services.chat.streaming.settings import MAX_MESSAGE_LENGTH

Preparer = Callable[[str], list[RichPart]]


@dataclass(frozen=True)
class DeliveryOptions:
    """Configuration of the final delivery as rich messages.

    ``max_message_length`` splits the plain-text fallback of a rejected part.
    """

    preparer: Preparer = prepare_response
    max_message_length: int = MAX_MESSAGE_LENGTH
    reply_to: ReplyTarget | None = None


_DEFAULT_DELIVERY_OPTIONS: DeliveryOptions = DeliveryOptions()


async def deliver_final_response(
    message: Message,
    response: str,
    *,
    options: DeliveryOptions = _DEFAULT_DELIVERY_OPTIONS,
) -> None:
    """Deliver the final response as new rich messages.

    Only the first message is linked to the user's message. A part that
    Telegram rejects is sent once more as plain text; network errors are
    never retried.
    """
    for number, part in enumerate(options.preparer(response)):
        await send_part(
            message,
            part,
            max_length=options.max_message_length,
            reply_to=options.reply_to if number == 0 else None,
        )


__all__ = ["DeliveryOptions", "deliver_final_response"]
