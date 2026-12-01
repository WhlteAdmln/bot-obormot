# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Exceptions raised while transcribing audio through the transcription backend."""

from typing import ClassVar

from bot_obormot.errors.base import AppError


class TranscriptionError(AppError):
    """Audio recognition failed in the transcription backend."""

    code: ClassVar[str] = "transcription_error"
    public_message: ClassVar[str] = "Audio transcription failed"


class TranscriptionEmptyAudioError(TranscriptionError):
    """No speech could be recognized in the audio."""

    code: ClassVar[str] = "transcription_empty_audio"
    public_message: ClassVar[str] = "No speech detected in audio"


class TranscriptionUnavailableError(TranscriptionError):
    """The audio transcription service is unavailable."""

    code: ClassVar[str] = "transcription_unavailable"
    public_message: ClassVar[str] = "Audio transcription service is unavailable"


class TranscriptionTimeoutError(TranscriptionError):
    """Timed out while waiting for the audio transcription service."""

    code: ClassVar[str] = "transcription_timeout"
    public_message: ClassVar[str] = "Audio transcription timed out"


class TranscriptionAPIError(TranscriptionError):
    """The audio transcription service returned an API error."""

    code: ClassVar[str] = "transcription_api_error"
    public_message: ClassVar[str] = "Audio transcription service returned an error"

    def __init__(self, status: int, detail: str = "") -> None:
        """Stores the HTTP status and the error detail from the response."""
        self.status = status
        self.detail = detail
        super().__init__(f"Transcription backend HTTP {status}: {detail}")
