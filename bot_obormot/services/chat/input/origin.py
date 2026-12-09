# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Name the origin of a forwarded message for the LLM and the history."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram.types import MessageOriginChat, MessageOriginHiddenUser, MessageOriginUser

from bot_obormot.common.text import marker_safe
from bot_obormot.services.chat.input import texts
from bot_obormot.services.telegram.message_text import message_text

if TYPE_CHECKING:
    from aiogram.types import Message, MessageOriginUnion


def _name(name: str) -> str:
    """Return a name without line breaks and brackets, so it cannot forge a marker."""
    return marker_safe(name).strip()


def _line(origin: MessageOriginUnion) -> str:
    """Name the user or the chat that wrote the forwarded message."""
    if isinstance(origin, MessageOriginUser):
        return texts.FORWARDED_FROM_USER_TEMPLATE.format(
            name=_name(origin.sender_user.full_name)
        )
    if isinstance(origin, MessageOriginHiddenUser):
        return texts.FORWARDED_FROM_USER_TEMPLATE.format(
            name=_name(origin.sender_user_name)
        )
    chat = origin.sender_chat if isinstance(origin, MessageOriginChat) else origin.chat
    signature = f" ({origin.author_signature})" if origin.author_signature else ""
    return texts.FORWARDED_FROM_CHAT_TEMPLATE.format(
        name=_name(f"{chat.full_name}{signature}")
    )


def origin_line(message: Message) -> str | None:
    """Return the line that names who wrote a forwarded message, or None."""
    return None if message.forward_origin is None else _line(message.forward_origin)


def framed(message: Message, text: str) -> str:
    """Put the origin line of a forwarded message before its text."""
    line = origin_line(message)
    return text if line is None else f"{line}\n{text}"


def framed_text(message: Message) -> str | None:
    """Return the text of a message after its origin line, or None without text."""
    text = message_text(message)
    return None if text is None else framed(message, text)
