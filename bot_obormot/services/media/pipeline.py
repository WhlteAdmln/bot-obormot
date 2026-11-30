# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Download and conversion of Telegram media into LLM-ready images."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from aiogram.types import Message

from bot_obormot.errors import MediaError
from bot_obormot.services.media.animation import extract_animation_frames
from bot_obormot.services.media.contact_sheet import build_contact_sheet
from bot_obormot.services.media.images import prepare_image
from bot_obormot.services.media.limited import run_limited
from bot_obormot.services.media.media_types import MEDIA_TYPE_IMAGE
from bot_obormot.services.media.slots import MediaSlots
from bot_obormot.services.media.sniff import verify_declared_type
from bot_obormot.services.media.texts import (
    ANIMATION_HAS_NO_FRAMES,
    MEDIA_PROCESSING_FAILED,
)

logger = logging.getLogger("bot_obormot.services.media")

_T = TypeVar("_T")

Downloader = Callable[[Message, str], Awaitable[bytes]]
AnimationExtractor = Callable[[bytes, str, asyncio.Semaphore], Awaitable[list[bytes]]]
ImagePreparer = Callable[[bytes], str]
ContactSheetBuilder = Callable[[list[bytes]], bytes]


@dataclass(frozen=True)
class MediaPipelineOptions:
    """Dependencies for media downloading and image preparation."""

    downloader: Downloader
    slots: MediaSlots
    animation_extractor: AnimationExtractor = extract_animation_frames
    image_preparer: ImagePreparer = prepare_image
    contact_sheet_builder: ContactSheetBuilder = build_contact_sheet


async def _run_limited(
    options: MediaPipelineOptions, func: Callable[..., _T], *args: object
) -> _T:
    """Run CPU-intensive image processing in at most N threads."""
    return await run_limited(options.slots.image_jobs, func, *args)


def _ensure_frames(frames: list[bytes]) -> None:
    """Rejects an animation that produced no frames."""
    if not frames:
        msg = ANIMATION_HAS_NO_FRAMES
        raise MediaError(msg)


async def _prepare_images(
    options: MediaPipelineOptions,
    data: bytes,
    media_type: str,
) -> list[str]:
    """Convert downloaded media into prepared images for the LLM."""
    if media_type == MEDIA_TYPE_IMAGE:
        return [await _run_limited(options, options.image_preparer, data)]

    frames = await options.animation_extractor(
        data, media_type, options.slots.animations
    )
    _ensure_frames(frames)

    # Send the Vision model one contact sheet with numbered frames,
    # rather than several independent image_url parts.
    contact_sheet = await _run_limited(options, options.contact_sheet_builder, frames)
    return [await _run_limited(options, options.image_preparer, contact_sheet)]


async def process_media(
    message: Message,
    media_type: str,
    file_id: str,
    *,
    options: MediaPipelineOptions,
) -> list[str]:
    """Download and convert media into images for the LLM."""
    data = await options.downloader(message, file_id)
    verify_declared_type(data, media_type)

    try:
        return await _prepare_images(options, data, media_type)

    except MediaError:
        raise

    except Exception as error:
        logger.exception(
            "Failed to prepare media for LLM: media_type=%s",
            media_type,
        )
        msg = MEDIA_PROCESSING_FAILED
        raise MediaError(msg) from error
