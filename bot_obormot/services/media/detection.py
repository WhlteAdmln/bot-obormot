# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Detection of media attached to Telegram messages."""

import logging
from collections.abc import Callable

from aiogram.types import Animation, Document, Message, Sticker, Video

from bot_obormot.services.media.animation.tgs import tgs_support_available
from bot_obormot.services.media.animation.video import video_support_available
from bot_obormot.services.media.media_types import MEDIA_TYPE_IMAGE, MEDIA_TYPE_TGS
from bot_obormot.services.telegram.limit import FileLimit

logger = logging.getLogger("bot_obormot.services.media")

_GIF_MIME_TYPE = "image/gif"
_WEBM_MIME_TYPE = "video/webm"
_MP4_MIME_TYPE = "video/mp4"
_PREFERRED_VIDEO_CODEC = "h264"
_DOCUMENT_MEDIA_TYPES = (
    (".gif", _GIF_MIME_TYPE, "gif"),
    (".webm", _WEBM_MIME_TYPE, "webm"),
    (".mp4", _MP4_MIME_TYPE, "mp4"),
)


def _sticker_media_info(
    sticker: Sticker, decoder_available: Callable[[], bool]
) -> tuple[str, str]:
    """Return the sticker, or its thumbnail when the sticker decoder is missing."""
    if not (sticker.is_animated or sticker.is_video):
        return sticker.file_id, MEDIA_TYPE_IMAGE
    media_type = MEDIA_TYPE_TGS if sticker.is_animated else "webm"
    if sticker.thumbnail is None or decoder_available():
        return sticker.file_id, media_type
    logger.info("Decoder of a %s sticker is missing, taking its thumbnail", media_type)
    return sticker.thumbnail.file_id, MEDIA_TYPE_IMAGE


def _document_media_info(document: Animation | Document) -> tuple[str, str] | None:
    """Returns the file_id and media type of a GIF or video file."""
    filename = (document.file_name or "").lower()
    mime_type = (document.mime_type or "").lower()

    for suffix, document_mime_type, media_type in _DOCUMENT_MEDIA_TYPES:
        if filename.endswith(suffix) or mime_type == document_mime_type:
            return document.file_id, media_type

    return None


def _video_file_id(video: Video, limit: FileLimit) -> str:
    """Return the video file or its largest h264-first quality within the limit."""
    if video.file_size is None or limit.fits(video.file_size):
        return video.file_id
    quality = max(
        (
            item
            for item in video.qualities or ()
            if item.file_size is not None and limit.fits(item.file_size)
        ),
        key=lambda item: (item.codec == _PREFERRED_VIDEO_CODEC, item.file_size),
        default=None,
    )
    if quality is None:
        return video.file_id
    logger.info(
        "Video of %d bytes exceeds the download limit, taking its %dx%d %s quality",
        video.file_size,
        quality.width,
        quality.height,
        quality.codec,
    )
    return quality.file_id


def get_media_info(
    message: Message,
    *,
    limit: FileLimit,
    tgs_available: Callable[[], bool] = tgs_support_available,
    video_available: Callable[[], bool] = video_support_available,
) -> tuple[str | None, str | None]:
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
        media_info = _video_file_id(message.video, limit), "mp4"
    elif message.sticker:
        media_info = _sticker_media_info(
            message.sticker,
            tgs_available if message.sticker.is_animated else video_available,
        )
    elif message.document:
        media_info = _document_media_info(message.document) or media_info
    return media_info
