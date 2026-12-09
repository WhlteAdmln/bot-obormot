# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Coordinate preparation of text, media, audio, and documents."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, cast

from bot_obormot.services.chat.input.audio_part import prepare_audio
from bot_obormot.services.chat.input.document_part import prepare_document
from bot_obormot.services.chat.input.inspection import inspect_message
from bot_obormot.services.chat.input.media_part import prepare_media
from bot_obormot.services.chat.input.models import (
    ConvertedMessage,
    MessageInfo,
    PreparedMessage,
)
from bot_obormot.services.chat.input.saved_text import build_saved_user_text
from bot_obormot.services.chat.input.user_content import (
    build_album_content,
    build_user_content,
)
from bot_obormot.settings import Settings, get_settings

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from aiogram.types import Message

    from bot_obormot.services.media.slots import MediaSlots
    from bot_obormot.services.telegram.limit import FileLimit

logger = logging.getLogger("bot_obormot.services.chat.input.prepare")


async def _convert(
    message: Message,
    info: MessageInfo,
    *,
    settings: Settings,
    downloader: Callable[[Message, str], Awaitable[bytes]],
    media_slots: MediaSlots,
) -> ConvertedMessage:
    """Download and convert the audio, media and document of one message."""
    image_urls: list[str] | None = None
    image_bytes: list[bytes] | None = None
    transcribed_text: str | None = None
    document_text: str | None = None
    document_format: str | None = None

    # The processing order is intentional: audio, media, then document.
    if info.has_audio:
        transcribed_text = await prepare_audio(
            message, info, downloader=downloader, settings=settings
        )

    if info.has_media:
        image_urls, image_bytes = await prepare_media(
            message, info, downloader=downloader, media_slots=media_slots
        )

    if info.has_document:
        document_text, document_format = await prepare_document(
            message, info, downloader=downloader, settings=settings
        )

    return ConvertedMessage(
        message=message,
        info=info,
        transcribed_text=transcribed_text,
        image_urls=image_urls,
        image_bytes=image_bytes,
        document_text=document_text,
        document_format=document_format,
    )


def _saved_text(item: ConvertedMessage, text_override: str | None = None) -> str:
    """Describe one converted message for the history."""
    return cast(
        "str",
        build_saved_user_text(
            item.message,
            item.info,
            text_override=text_override,
            transcribed_text=item.transcribed_text,
            document_format=item.document_format,
        ),
    )


async def prepare_message(
    message: Message,
    info: MessageInfo,
    text_override: str | None = None,
    settings: Settings | None = None,
    *,
    downloader: Callable[[Message, str], Awaitable[bytes]],
    media_slots: MediaSlots,
) -> PreparedMessage:
    """Download and process incoming content."""
    if settings is None:
        settings = get_settings()

    item = await _convert(
        message,
        info,
        settings=settings,
        downloader=downloader,
        media_slots=media_slots,
    )

    user_content = build_user_content(
        message,
        info,
        text_override=text_override,
        transcribed_text=item.transcribed_text,
        image_urls=item.image_urls,
        document_text=item.document_text,
    )

    # PreparedMessage keeps its historical annotations; the values are passed
    # through unchanged, so only the static type is narrowed here.
    return PreparedMessage(
        user_content=cast("str", user_content),
        saved_user_text=_saved_text(item, text_override),
        image_bytes=item.image_bytes,
    )


async def prepare_album(
    messages: Sequence[Message],
    settings: Settings | None = None,
    *,
    downloader: Callable[[Message, str], Awaitable[bytes]],
    media_slots: MediaSlots,
    limit: FileLimit,
) -> PreparedMessage:
    """Download and process the items of an album as one request."""
    if settings is None:
        settings = get_settings()

    items = [
        await _convert(
            message,
            inspect_message(message, limit=limit),
            settings=settings,
            downloader=downloader,
            media_slots=media_slots,
        )
        for message in messages
    ]
    images = [image for item in items for image in item.image_bytes or ()]

    return PreparedMessage(
        user_content=cast("str", build_album_content(items)),
        saved_user_text="\n".join(_saved_text(item) for item in items),
        image_bytes=images or None,
    )
