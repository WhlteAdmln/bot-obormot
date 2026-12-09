# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Default text prompts for media messages."""

from aiogram.types import Message

from bot_obormot.services.media.media_types import MEDIA_TYPE_IMAGE
from bot_obormot.services.media.texts import (
    ANIMATION_MEDIA_PROMPT,
    IMAGE_MEDIA_PROMPT,
    STICKER_FRAME_MEDIA_PROMPT,
    STICKER_MEDIA_PROMPT,
)
from bot_obormot.services.telegram.message_text import message_caption


def _still_prompt(message: Message, media_type: str | None) -> str:
    """Return the prompt of a photo, a static sticker or a sticker thumbnail."""
    if not message.sticker:
        return IMAGE_MEDIA_PROMPT
    is_moving = message.sticker.is_animated or message.sticker.is_video
    return (
        STICKER_FRAME_MEDIA_PROMPT
        if is_moving and media_type == MEDIA_TYPE_IMAGE
        else STICKER_MEDIA_PROMPT
    )


def get_media_prompt(message: Message, media_type: str | None) -> str:
    """Build the text portion of a multimodal request."""
    caption = message_caption(message)
    if caption:
        return caption

    if media_type in {"tgs", "webm", "gif", "mp4"}:
        return ANIMATION_MEDIA_PROMPT

    return _still_prompt(message, media_type)
