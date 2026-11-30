# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Public exceptions raised by bot services."""

from bot_obormot.errors.base import (
    AppError,
    DatabaseError,
    InputTooLongError,
    MediaError,
    ValidationError,
)
from bot_obormot.errors.documents import (
    DocumentAPIError,
    DocumentError,
    DocumentTimeoutError,
    DocumentTooLongError,
    DocumentUnavailableError,
)
from bot_obormot.errors.llm import (
    LLMAPIError,
    LLMEmptyResponseError,
    LLMError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from bot_obormot.errors.telegram import TelegramError, TelegramFileTooBigError
from bot_obormot.errors.transcription import (
    TranscriptionAPIError,
    TranscriptionEmptyAudioError,
    TranscriptionError,
    TranscriptionTimeoutError,
    TranscriptionUnavailableError,
)

__all__ = [
    "AppError",
    "DatabaseError",
    "DocumentAPIError",
    "DocumentError",
    "DocumentTimeoutError",
    "DocumentTooLongError",
    "DocumentUnavailableError",
    "InputTooLongError",
    "LLMAPIError",
    "LLMEmptyResponseError",
    "LLMError",
    "LLMTimeoutError",
    "LLMUnavailableError",
    "MediaError",
    "TelegramError",
    "TelegramFileTooBigError",
    "TranscriptionAPIError",
    "TranscriptionEmptyAudioError",
    "TranscriptionError",
    "TranscriptionTimeoutError",
    "TranscriptionUnavailableError",
    "ValidationError",
]
