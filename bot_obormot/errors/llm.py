# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Exceptions raised while talking to the LLM server."""

from typing import ClassVar

from bot_obormot.errors.base import AppError


class LLMError(AppError):
    """An error occurred while interacting with the LLM."""

    code: ClassVar[str] = "llm_error"


class LLMUnavailableError(LLMError):
    """The LLM is unavailable or the connection could not be established."""

    code: ClassVar[str] = "llm_unavailable"


class LLMTimeoutError(LLMError):
    """Timed out while waiting for an LLM response."""

    code: ClassVar[str] = "llm_timeout"


class LLMAPIError(LLMError):
    """The LLM returned an API error."""

    code: ClassVar[str] = "llm_api_error"

    def __init__(self, status: int, detail: str = "") -> None:
        """Stores the HTTP status and the error detail from the response."""
        self.status = status
        self.detail = detail
        super().__init__(f"LLM API HTTP {status}: {detail}")


class LLMContextTooSmallError(LLMError):
    """The model context cannot hold the system prompt and the current message."""

    code: ClassVar[str] = "llm_context_too_small"


class LLMInvalidHistoryError(LLMError):
    """The stored chat history has an invalid structure or role order."""

    code: ClassVar[str] = "llm_invalid_history"


class LLMEmptyResponseError(LLMError):
    """The LLM finished without producing any answer text."""

    code: ClassVar[str] = "llm_empty_response"

    def __init__(self, finish_reason: str | None = None) -> None:
        """Stores why the generation stopped, as reported by the server."""
        self.finish_reason = finish_reason
        super().__init__(f"LLM returned an empty response: {finish_reason}")
