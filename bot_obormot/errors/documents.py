# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Exceptions raised while processing documents."""

from typing import ClassVar

from bot_obormot.errors.base import AppError


class DocumentError(AppError):
    """Document processing failed."""

    code: ClassVar[str] = "document_error"


class DocumentNotConfiguredError(DocumentError):
    """The document backend is not configured, so documents are not accepted."""

    code: ClassVar[str] = "document_not_configured"


class DocumentUnavailableError(DocumentError):
    """Document backend is unavailable."""

    code: ClassVar[str] = "document_unavailable"


class DocumentTimeoutError(DocumentError):
    """Timed out while waiting for the document backend."""

    code: ClassVar[str] = "document_timeout"


class DocumentAPIError(DocumentError):
    """Document backend returned an API error."""

    code: ClassVar[str] = "document_api_error"

    def __init__(self, status: int, detail: str = "") -> None:
        """Stores the HTTP status and the error detail from the response."""
        self.status = status
        self.detail = detail
        super().__init__(f"Document backend HTTP {status}: {detail}")


class DocumentResponseError(DocumentError):
    """The document backend answered with a body the bot cannot read."""

    code: ClassVar[str] = "document_response_error"


class DocumentTooLongError(DocumentError):
    """The extracted text exceeds the maximum allowed length."""

    code: ClassVar[str] = "document_too_long"


class DocumentEmptyError(DocumentError):
    """The document has no text that the backend could extract."""

    code: ClassVar[str] = "document_empty"
