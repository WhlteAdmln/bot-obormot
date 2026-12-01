# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Prepare audio and retrieve its transcription."""

from __future__ import annotations

import logging
from functools import partial
from typing import TYPE_CHECKING, cast

from bot_obormot.errors import TranscriptionNotConfiguredError
from bot_obormot.services.audio import transcribe_audio, validate_audio_duration
from bot_obormot.settings import Settings, get_settings

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiogram.types import Message

    from bot_obormot.services.chat.input.models import MessageInfo

logger = logging.getLogger("bot_obormot.services.chat.input.audio_part")


async def prepare_audio(
    message: Message,
    info: MessageInfo,
    *,
    duration_validator: Callable[..., object] | None = None,
    downloader: Callable[..., Awaitable[bytes]],
    transcriber: Callable[..., Awaitable[str]] | None = None,
    settings: Settings | None = None,
) -> str:
    """Download audio and return its transcription from the transcription backend.

    Raises ``TranscriptionNotConfiguredError`` before the download when
    ``TRANSCRIPTION_BASE_URL`` is empty.
    """
    if settings is None:
        settings = get_settings()

    if not settings.TRANSCRIPTION_BASE_URL:
        msg = "TRANSCRIPTION_BASE_URL is not configured"
        raise TranscriptionNotConfiguredError(msg)

    if duration_validator is None:
        duration_validator = validate_audio_duration

    duration_validator(message)

    logger.info("AUDIO: starting download from Telegram")

    audio_data = await downloader(
        message,
        cast("str", info.audio_file_id),
    )

    logger.info(
        "AUDIO: file downloaded, size: %s bytes",
        len(audio_data),
    )

    logger.info("AUDIO: sending file to the transcription backend")

    transcribe: Callable[..., Awaitable[str]] = (
        partial(transcribe_audio, settings=settings)
        if transcriber is None
        else transcriber
    )
    transcribed_text = await transcribe(
        audio_data,
        cast("str", info.audio_filename),
    )

    logger.info("AUDIO: recognized %d characters", len(transcribed_text))

    return transcribed_text
