# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Build incoming message content for the LLM."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from bot_obormot.common.text import marker_safe
from bot_obormot.common.validation import validate_input_text
from bot_obormot.services.chat.input import texts
from bot_obormot.services.chat.input.origin import framed, framed_text, origin_line
from bot_obormot.services.documents.client import MAX_DOCUMENT_NAME_LENGTH
from bot_obormot.services.llm.constants import PART_TYPE_TEXT
from bot_obormot.services.media import get_user_content
from bot_obormot.services.media.media_types import ANIMATION_MEDIA_TYPES
from bot_obormot.services.media.texts import ANIMATION_CONTACT_SHEET_INSTRUCTION
from bot_obormot.services.telegram.message_text import message_caption

if TYPE_CHECKING:
    from collections.abc import Sequence

    from aiogram.types import Document, Message

    from bot_obormot.common.llm_messages import ContentPart, TextPart
    from bot_obormot.services.chat.input.models import ConvertedMessage, MessageInfo


def _audio_content(message: Message, transcribed_text: str | None) -> str | None:
    """Return the transcript, framed by the caption when the message has one."""
    caption = message_caption(message)
    if caption:
        return texts.RECOGNIZED_SPEECH_TEMPLATE.format(
            caption=caption,
            transcribed_text=transcribed_text,
        )

    return transcribed_text


def document_name(document: Document) -> str:
    """Return the file name without line breaks and brackets, cut to the limit."""
    return marker_safe(document.file_name or "document")[:MAX_DOCUMENT_NAME_LENGTH]


def _document_content(
    message: Message,
    info: MessageInfo,
    document_text: str | None,
) -> str:
    """Return the document text with its sanitized name and the caption."""
    # has_document is only set when the message carries a document.
    content = texts.DOCUMENT_CONTENT_TEMPLATE.format(
        filename=document_name(cast("Document", info.document)),
        document_text=document_text,
    )

    caption = message_caption(message)
    if caption:
        content = f"{caption}\n\n{content}"

    return content


def _select_content(
    message: Message,
    info: MessageInfo,
    text_override: str | None,
    transcribed_text: str | None,
    image_urls: list[str] | None,
    document_text: str | None,
) -> str | list[ContentPart] | None:
    """Pick the content that matches the kind of message.

    A text arrives already framed by the origin of each message it combines, so
    only the other kinds get the origin line here.
    """
    content: str | list[ContentPart] | None
    if info.has_audio:
        content = _audio_content(message, transcribed_text)
    elif info.has_media:
        content = get_user_content(message, image_urls, info.media_type)
    elif info.has_document:
        content = _document_content(message, info, document_text)
    else:
        return text_override if text_override is not None else framed_text(message)
    return _framed_content(message, content)


def build_user_content(
    message: Message,
    info: MessageInfo,
    *,
    text_override: str | None,
    transcribed_text: str | None,
    image_urls: list[str] | None,
    document_text: str | None,
) -> str | list[ContentPart] | None:
    """Build text or multimodal content for the LLM."""
    user_content = _select_content(
        message, info, text_override, transcribed_text, image_urls, document_text
    )

    if isinstance(user_content, str):
        validate_input_text(user_content)

    return user_content


def _text_part(text: str) -> TextPart:
    """Wrap text in a text part of multimodal content."""
    return {"type": "text", "text": text}


def _framed_parts(message: Message, parts: list[ContentPart]) -> list[ContentPart]:
    """Put the origin line of a forwarded message before its content parts."""
    line = origin_line(message)
    return parts if line is None else [_text_part(line), *parts]


def _framed_content(
    message: Message, content: str | list[ContentPart] | None
) -> str | list[ContentPart] | None:
    """Put the origin line of a forwarded message before its content."""
    if isinstance(content, list):
        return _framed_parts(message, content)
    return None if content is None else framed(message, content)


def _album_media_parts(item: ConvertedMessage) -> list[ContentPart]:
    """Return the caption, the contact sheet note and the images of an album item."""
    parts: list[ContentPart] = []
    caption = message_caption(item.message)
    if caption:
        parts.append(_text_part(caption))
    if item.info.media_type in ANIMATION_MEDIA_TYPES:
        parts.append(_text_part(ANIMATION_CONTACT_SHEET_INSTRUCTION.strip()))
    parts.extend(
        {"type": "image_url", "image_url": {"url": url}}
        for url in item.image_urls or ()
    )
    return parts


def _album_item_parts(item: ConvertedMessage) -> list[ContentPart]:
    """Return the content parts of one album item by its kind."""
    if item.info.has_audio:
        transcript = _audio_content(item.message, item.transcribed_text)
        return [_text_part(cast("str", transcript))]
    if item.info.has_media:
        return _album_media_parts(item)
    return [_text_part(_document_content(item.message, item.info, item.document_text))]


def build_album_content(items: Sequence[ConvertedMessage]) -> list[ContentPart]:
    """Build one multimodal request from the items of an album in album order.

    An album of images without any caption gets a question about its images.
    """
    parts: list[ContentPart] = []
    if any(item.info.has_media for item in items) and not any(
        message_caption(item.message) for item in items
    ):
        parts.append(_text_part(texts.ALBUM_MEDIA_PROMPT))
    for item in items:
        parts.extend(_framed_parts(item.message, _album_item_parts(item)))
    validate_input_text(
        "".join(
            cast("TextPart", part)["text"]
            for part in parts
            if part["type"] == PART_TYPE_TEXT
        )
    )
    return parts
