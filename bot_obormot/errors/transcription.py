# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Exceptions raised while transcribing audio through the transcription backend."""

from typing import ClassVar

from bot_obormot.errors.base import AppError


class TranscriptionError(AppError):
    """Audio recognition failed in the transcription backend."""

    code: ClassVar[str] = "transcription_error"


class TranscriptionEmptyAudioError(TranscriptionError):
    """No speech could be recognized in the audio."""

    code: ClassVar[str] = "transcription_empty_audio"


class TranscriptionNotConfiguredError(TranscriptionError):
    """The transcription backend is not configured, so audio is not accepted."""

    code: ClassVar[str] = "transcription_not_configured"


class TranscriptionUnavailableError(TranscriptionError):
    """The audio transcription service is unavailable."""

    code: ClassVar[str] = "transcription_unavailable"


class TranscriptionTimeoutError(TranscriptionError):
    """Timed out while waiting for the audio transcription service."""

    code: ClassVar[str] = "transcription_timeout"


class TranscriptionAPIError(TranscriptionError):
    """The audio transcription service returned an API error."""

    code: ClassVar[str] = "transcription_api_error"

    def __init__(self, status: int, detail: str = "") -> None:
        """Stores the HTTP status and the error detail from the response."""
        self.status = status
        self.detail = detail
        super().__init__(f"Transcription backend HTTP {status}: {detail}")
