# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Final delivery of the complete response to the Telegram user."""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from aiogram.types import Message

from bot_obormot.services.chat.formatting import RichPart, prepare_response
from bot_obormot.services.chat.reply import ReplyTarget
from bot_obormot.services.chat.streaming.sending import (
    UNKNOWN_DELIVERY_ERRORS,
    RichEdit,
    answer_plain,
    edit_part,
    edit_rich_message,
    send_part,
)
from bot_obormot.services.chat.streaming.settings import MAX_MESSAGE_LENGTH

logger = logging.getLogger("bot_obormot.handlers.chat")

Preparer = Callable[[str], list[RichPart]]
SafeEdit = Callable[..., Awaitable[None]]


@dataclass(frozen=True)
class DeliveryOptions:
    """Configuration of the final delivery as rich messages.

    ``max_message_length`` splits the plain-text fallback of a rejected part.
    """

    preparer: Preparer = prepare_response
    edit_rich: RichEdit = edit_rich_message
    max_message_length: int = MAX_MESSAGE_LENGTH
    user_id: int | None = None
    reply_to: ReplyTarget | None = None


_DEFAULT_DELIVERY_OPTIONS: DeliveryOptions = DeliveryOptions()


async def _send_all(
    message: Message,
    parts: list[RichPart],
    options: DeliveryOptions,
    reply_to: ReplyTarget | None,
) -> None:
    """Send parts; only the first one is linked to the user's message."""
    for number, part in enumerate(parts):
        await send_part(
            message,
            part,
            max_length=options.max_message_length,
            reply_to=reply_to if number == 0 else None,
        )


async def deliver_final_response(
    message: Message,
    response: str,
    status: Message | None,
    safe_edit: SafeEdit,
    *,
    options: DeliveryOptions = _DEFAULT_DELIVERY_OPTIONS,
) -> None:
    """Deliver the final response as rich messages.

    A part that Telegram rejects is sent once more as plain text; network
    errors are never retried.
    """
    parts = options.preparer(response)

    if not parts:
        return

    # Send the complete response when streaming was not started.
    if status is None:
        await _send_all(message, parts, options, options.reply_to)
        return

    # Replace the last streaming message with the first part. The streaming
    # message was created as a reply, so the link is kept by the edit.
    try:
        rest = await edit_part(
            status,
            parts[0],
            (options.edit_rich, safe_edit),
            options.max_message_length,
        )

    except UNKNOWN_DELIVERY_ERRORS:
        # The edit may have been applied; sending again could duplicate it.
        raise

    except Exception:
        logger.warning(
            "Could not finalize streaming response for user_id=%s. "
            "Sending complete response again.",
            options.user_id,
            exc_info=True,
        )

        # Telegram rejected the edit, so the complete response is sent anew.
        await _send_all(message, parts, options, options.reply_to)
        return

    await answer_plain(message, rest, None)
    await _send_all(message, parts[1:], options, None)


__all__ = ["DeliveryOptions", "deliver_final_response"]
