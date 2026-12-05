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
    DocumentEmptyError,
    DocumentError,
    DocumentNotConfiguredError,
    DocumentResponseError,
    DocumentTimeoutError,
    DocumentTooLongError,
    DocumentUnavailableError,
)
from bot_obormot.errors.llm import (
    LLMAPIError,
    LLMContextTooSmallError,
    LLMEmptyResponseError,
    LLMError,
    LLMInvalidHistoryError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from bot_obormot.errors.telegram import TelegramError, TelegramFileTooBigError
from bot_obormot.errors.transcription import (
    TranscriptionAPIError,
    TranscriptionEmptyAudioError,
    TranscriptionError,
    TranscriptionNotConfiguredError,
    TranscriptionTimeoutError,
    TranscriptionUnavailableError,
)

__all__ = [
    "AppError",
    "DatabaseError",
    "DocumentAPIError",
    "DocumentEmptyError",
    "DocumentError",
    "DocumentNotConfiguredError",
    "DocumentResponseError",
    "DocumentTimeoutError",
    "DocumentTooLongError",
    "DocumentUnavailableError",
    "InputTooLongError",
    "LLMAPIError",
    "LLMContextTooSmallError",
    "LLMEmptyResponseError",
    "LLMError",
    "LLMInvalidHistoryError",
    "LLMTimeoutError",
    "LLMUnavailableError",
    "MediaError",
    "TelegramError",
    "TelegramFileTooBigError",
    "TranscriptionAPIError",
    "TranscriptionEmptyAudioError",
    "TranscriptionError",
    "TranscriptionNotConfiguredError",
    "TranscriptionTimeoutError",
    "TranscriptionUnavailableError",
    "ValidationError",
]
