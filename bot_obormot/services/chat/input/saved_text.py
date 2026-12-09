# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Build the text representation of a message for chat history."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from bot_obormot.services.chat.input import texts
from bot_obormot.services.chat.input.origin import framed, framed_text
from bot_obormot.services.chat.input.user_content import document_name
from bot_obormot.services.telegram.message_text import message_caption

if TYPE_CHECKING:
    from aiogram.types import Document, Message

    from bot_obormot.services.chat.input.models import MessageInfo


def _audio_history_text(message: Message, transcribed_text: str | None) -> str:
    """Describe a voice message by its transcript and caption."""
    text = texts.AUDIO_HISTORY_TEMPLATE.format(transcribed_text=transcribed_text)
    caption = message_caption(message)

    if caption:
        text = f"{caption}\n\n{text}"

    return text


def _media_history_text(message: Message, info: MessageInfo) -> str:
    """Describe an image or animation, followed by the caption."""
    if info.media_type in {"tgs", "webm", "gif", "mp4"}:
        text = texts.ANIMATION_HISTORY_TEMPLATE.format(media_type=info.media_type)
    elif message.photo:
        text = texts.PHOTO_HISTORY_TEXT
    elif message.sticker:
        text = texts.STICKER_HISTORY_TEXT
    else:
        text = texts.IMAGE_HISTORY_TEXT

    caption = message_caption(message)
    if caption:
        text += f" {caption}"

    return text


def _document_history_text(
    message: Message,
    info: MessageInfo,
    document_format: str | None,
) -> str:
    """Describe a document by its name and format, followed by the caption."""
    # has_document is only set when the message carries a document.
    text = texts.DOCUMENT_HISTORY_TEMPLATE.format(
        filename=document_name(cast("Document", info.document)),
        document_format=cast("str", document_format).upper(),
    )

    caption = message_caption(message)
    if caption:
        text += f" {caption}"

    return text


def build_saved_user_text(
    message: Message,
    info: MessageInfo,
    *,
    text_override: str | None,
    transcribed_text: str | None,
    document_format: str | None,
) -> str | None:
    """Build the text description of a message for the database.

    A text arrives already framed by the origin of each message it combines, so
    only the other kinds get the origin line here.
    """
    saved_text: str
    if info.has_audio:
        saved_text = _audio_history_text(message, transcribed_text)
    elif info.has_media:
        saved_text = _media_history_text(message, info)
    elif info.has_document:
        saved_text = _document_history_text(message, info, document_format)
    else:
        return text_override if text_override is not None else framed_text(message)
    return framed(message, saved_text)
