# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Ordered catalog of chat error handling rules.

The item order matches the original ``elif`` sequence, including specialized
subclasses before their base classes.
"""

from dataclasses import dataclass

from bot_obormot.errors import (
    DatabaseError,
    DocumentAPIError,
    DocumentEmptyError,
    DocumentNotConfiguredError,
    DocumentResponseError,
    DocumentTimeoutError,
    DocumentTooLongError,
    DocumentUnavailableError,
    InputTooLongError,
    LLMAPIError,
    LLMContextTooSmallError,
    LLMEmptyResponseError,
    LLMInvalidHistoryError,
    LLMTimeoutError,
    LLMUnavailableError,
    MediaError,
    TelegramError,
    TelegramFileTooBigError,
    TranscriptionAPIError,
    TranscriptionEmptyAudioError,
    TranscriptionError,
    TranscriptionNotConfiguredError,
    TranscriptionTimeoutError,
    TranscriptionUnavailableError,
)


@dataclass(frozen=True)
class ChatErrorRule:
    """Maps an error type to the log entry it produces.

    The user text is not stored here: it is chosen by the error ``code`` in
    ``bot_obormot.services.chat.errors.texts``.
    """

    error_type: type[Exception]
    log_method: str | None = None
    log_template: str | None = None
    log_fields: tuple[str, ...] = ()
    traceback: bool = False


CHAT_ERROR_RULES: tuple[ChatErrorRule, ...] = (
    ChatErrorRule(InputTooLongError),
    ChatErrorRule(
        TelegramFileTooBigError,
        "warning",
        "Telegram file is too big to download, user_id=%s",
        ("user_id",),
    ),
    ChatErrorRule(DocumentTooLongError),
    ChatErrorRule(
        DocumentEmptyError,
        "info",
        "Document without extractable text from user_id=%s",
        ("user_id",),
    ),
    ChatErrorRule(
        DocumentNotConfiguredError,
        "info",
        "Document declined because DOCUMENT_BASE_URL is empty, user_id=%s",
        ("user_id",),
    ),
    ChatErrorRule(
        DocumentTimeoutError,
        "warning",
        "Document processing timed out for user_id=%s",
        ("user_id",),
    ),
    ChatErrorRule(
        DocumentUnavailableError,
        "error",
        "Document backend unavailable for user_id=%s: %s",
        ("user_id", "error"),
    ),
    ChatErrorRule(
        DocumentAPIError,
        "error",
        "Document backend API error for user_id=%s: HTTP %s, %s",
        ("user_id", "status", "detail"),
    ),
    ChatErrorRule(
        DocumentResponseError,
        "error",
        "Document backend returned an invalid response for user_id=%s: %s",
        ("user_id", "error"),
    ),
    ChatErrorRule(
        TranscriptionNotConfiguredError,
        "info",
        "Audio declined because TRANSCRIPTION_BASE_URL is empty, user_id=%s",
        ("user_id",),
    ),
    ChatErrorRule(
        TranscriptionEmptyAudioError,
        "info",
        "No speech detected in audio from user_id=%s",
        ("user_id",),
    ),
    ChatErrorRule(
        TranscriptionTimeoutError,
        "warning",
        "Transcription backend request timed out for user_id=%s",
        ("user_id",),
    ),
    ChatErrorRule(
        TranscriptionUnavailableError,
        "error",
        "Transcription backend is unavailable for user_id=%s: %s",
        ("user_id", "error"),
    ),
    ChatErrorRule(
        TranscriptionAPIError,
        "error",
        "Transcription backend API error for user_id=%s: HTTP %s, %s",
        ("user_id", "status", "detail"),
    ),
    ChatErrorRule(
        TranscriptionError,
        "error",
        "Transcription backend error for user_id=%s",
        ("user_id",),
        traceback=True,
    ),
    ChatErrorRule(
        MediaError,
        "warning",
        "Media processing failed for user_id=%s: %s",
        ("user_id", "error"),
    ),
    ChatErrorRule(
        TelegramError,
        "error",
        "Telegram operation failed for user_id=%s",
        ("user_id",),
        traceback=True,
    ),
    ChatErrorRule(
        LLMTimeoutError,
        "warning",
        "LLM request timed out for user_id=%s",
        ("user_id",),
    ),
    ChatErrorRule(
        LLMUnavailableError,
        "error",
        "LLM is unavailable for user_id=%s: %s",
        ("user_id", "error"),
    ),
    ChatErrorRule(
        LLMAPIError,
        "error",
        "LLM API error for user_id=%s: HTTP %s, %s",
        ("user_id", "status", "detail"),
    ),
    ChatErrorRule(
        LLMEmptyResponseError,
        "warning",
        "LLM returned an empty response for user_id=%s: %s",
        ("user_id", "error"),
    ),
    ChatErrorRule(
        LLMContextTooSmallError,
        "warning",
        "LLM context is too small for user_id=%s: %s",
        ("user_id", "error"),
    ),
    ChatErrorRule(
        LLMInvalidHistoryError,
        "error",
        "Invalid chat history for user_id=%s: %s",
        ("user_id", "error"),
    ),
    ChatErrorRule(
        DatabaseError,
        "error",
        "Database operation failed for user_id=%s",
        ("user_id",),
        traceback=True,
    ),
)

__all__ = [
    "CHAT_ERROR_RULES",
    "ChatErrorRule",
]
