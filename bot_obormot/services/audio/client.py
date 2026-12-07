# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Client for the transcription backend API."""

import logging
from http import HTTPStatus
from pathlib import Path

import aiohttp

from bot_obormot.common.text import log_safe
from bot_obormot.errors import (
    TranscriptionAPIError,
    TranscriptionEmptyAudioError,
    TranscriptionTimeoutError,
    TranscriptionUnavailableError,
)
from bot_obormot.services.backend_http import (
    bearer_headers,
    endpoint_url,
    file_form,
    post_form,
    require_base_url,
)
from bot_obormot.settings import Settings, get_settings

logger = logging.getLogger(__name__)


def _extract_text(result: object) -> str:
    """Returns the transcribed text from the backend response or raises."""
    if not isinstance(result, dict):
        raise TranscriptionAPIError(
            502,
            "Transcription backend returned an unexpected response",
        )

    text = result.get("text")
    if text is None:
        text = ""
    if not isinstance(text, str):
        raise TranscriptionAPIError(
            502,
            "Transcription backend returned an unexpected response",
        )

    text = text.strip()
    if not text:
        msg = "No speech detected in audio"
        raise TranscriptionEmptyAudioError(msg)

    return text


async def _post_audio(
    url: str,
    form: aiohttp.FormData,
    client_timeout: aiohttp.ClientTimeout,
    headers: dict[str, str],
) -> object:
    """Post the audio form and return the decoded JSON response."""
    response = await post_form(url, form, client_timeout, headers)
    if response.status != HTTPStatus.OK:
        raise TranscriptionAPIError(response.status, response.detail)

    if response.body is None:
        raise TranscriptionAPIError(
            502,
            "Transcription backend response is too large",
        )

    try:
        return response.json()
    except ValueError as error:
        raise TranscriptionAPIError(
            502,
            "Transcription backend returned invalid JSON",
        ) from error


async def transcribe_audio(
    audio_data: bytes,
    filename: str = "audio.ogg",
    *,
    settings: Settings | None = None,
) -> str:
    """Send audio to the transcription backend and return the transcribed text."""
    settings = get_settings() if settings is None else settings
    base_url = require_base_url(
        settings.TRANSCRIPTION_BASE_URL,
        "TRANSCRIPTION_BASE_URL",
        TranscriptionUnavailableError,
    )

    # The filename is also embedded in a multipart header. Normalize it before
    # handing it to aiohttp so CR/LF and other control characters cannot break
    # the header (or be used for header injection).
    safe_filename = log_safe(Path(filename or "audio.ogg").name, limit=255)

    form = file_form(audio_data, safe_filename)

    timeout = aiohttp.ClientTimeout(total=settings.TRANSCRIPTION_TIMEOUT)
    headers = bearer_headers(settings.TRANSCRIPTION_API_KEY)

    logger.info(
        "Sending audio to the transcription backend: filename=%s, size=%s",
        safe_filename,
        len(audio_data),
    )

    try:
        result = await _post_audio(
            endpoint_url(base_url, "transcribe"),
            form,
            timeout,
            headers,
        )

    except TimeoutError as error:
        msg = "Transcription backend request timed out"
        raise TranscriptionTimeoutError(msg) from error

    except aiohttp.ClientError as error:
        msg = f"Transcription backend connection error: {error}"
        raise TranscriptionUnavailableError(msg) from error

    text = _extract_text(result)

    logger.info("Transcription received from the backend: %d chars", len(text))
    return text
