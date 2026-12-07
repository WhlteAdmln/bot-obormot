# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Detection of media attached to Telegram messages."""

from aiogram.types import Animation, Document, Message, Sticker

_GIF_MIME_TYPE = "image/gif"
_WEBM_MIME_TYPE = "video/webm"
_MP4_MIME_TYPE = "video/mp4"
_DOCUMENT_MEDIA_TYPES = (
    (".gif", _GIF_MIME_TYPE, "gif"),
    (".webm", _WEBM_MIME_TYPE, "webm"),
    (".mp4", _MP4_MIME_TYPE, "mp4"),
)


def _sticker_media_info(sticker: Sticker) -> tuple[str, str]:
    """Returns the file_id and media type of a sticker."""
    if sticker.is_animated:
        return sticker.file_id, "tgs"

    if sticker.is_video:
        return sticker.file_id, "webm"

    return sticker.file_id, "image"


def _document_media_info(document: Animation | Document) -> tuple[str, str] | None:
    """Returns the file_id and media type of a GIF or video file."""
    filename = (document.file_name or "").lower()
    mime_type = (document.mime_type or "").lower()

    for suffix, document_mime_type, media_type in _DOCUMENT_MEDIA_TYPES:
        if filename.endswith(suffix) or mime_type == document_mime_type:
            return document.file_id, media_type

    return None


def get_media_info(message: Message) -> tuple[str | None, str | None]:
    """Determine the type and file ID of incoming media."""
    media_info: tuple[str | None, str | None] = (None, None)
    if message.photo:
        media_info = message.photo[-1].file_id, "image"
    elif message.animation:
        media_info = _document_media_info(message.animation) or (
            message.animation.file_id,
            "mp4",
        )
    elif message.video:
        media_info = message.video.file_id, "mp4"
    elif message.sticker:
        media_info = _sticker_media_info(message.sticker)
    elif message.document:
        media_info = _document_media_info(message.document) or media_info
    return media_info
