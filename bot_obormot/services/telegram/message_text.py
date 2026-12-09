# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Plain text of incoming Telegram messages for the LLM."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram.enums import MessageEntityType
from aiogram.utils.text_decorations import TextDecoration
from typing_extensions import override

from bot_obormot.services.telegram.rich_text import hyperlink, rich_message_text

if TYPE_CHECKING:
    from aiogram.types import Message, MessageEntity


def _unchanged(
    _decoration: TextDecoration, value: str, *_details: object, **_named: object
) -> str:
    """Return the text of an entity without its formatting."""
    return value


class _PlainDecoration(TextDecoration):
    """Text of a message as the user sees it, with the addresses of hidden links.

    The LLM reads plain text, so markup and escapes would only add noise, while
    the address behind a text link is often what the user asks about. A text
    mention keeps its name alone, since the identifier of a user means nothing
    to the model. Every other entity keeps its text without formatting.
    """

    @override
    def apply_entity(self, entity: MessageEntity, text: str) -> str:
        """Spell out the address of a text link and keep any other entity as text."""
        if entity.type == MessageEntityType.TEXT_LINK and entity.url:
            return hyperlink(text, entity.url)
        return super().apply_entity(entity, text)

    link = bold = italic = code = pre = pre_language = underline = _unchanged
    strikethrough = spoiler = quote = custom_emoji = blockquote = _unchanged
    expandable_blockquote = date_time = _unchanged


def _plain(text: str | None, entities: list[MessageEntity] | None) -> str | None:
    """Return the text with the addresses of its links, or None without text."""
    return None if text is None else _PlainDecoration().unparse(text, entities)


def message_text(message: Message) -> str | None:
    """Return the text of a message or of its rich content, or None without text."""
    if message.rich_message is not None:
        return rich_message_text(message.rich_message)
    return _plain(message.text, message.entities)


def message_caption(message: Message) -> str | None:
    """Return the caption of a message with the addresses of its links."""
    return _plain(message.caption, message.caption_entities)
