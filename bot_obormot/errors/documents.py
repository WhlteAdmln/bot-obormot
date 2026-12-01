# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Exceptions raised while processing documents."""

from typing import ClassVar

from bot_obormot.errors.base import AppError


class DocumentError(AppError):
    """Document processing failed."""

    code: ClassVar[str] = "document_error"
    public_message: ClassVar[str] = "Document processing failed"


class DocumentUnavailableError(DocumentError):
    """Document backend is unavailable."""

    code: ClassVar[str] = "document_unavailable"
    public_message: ClassVar[str] = "Document backend is unavailable"


class DocumentTimeoutError(DocumentError):
    """Timed out while waiting for the document backend."""

    code: ClassVar[str] = "document_timeout"
    public_message: ClassVar[str] = "Document backend timed out"


class DocumentAPIError(DocumentError):
    """Document backend returned an API error."""

    code: ClassVar[str] = "document_api_error"
    public_message: ClassVar[str] = "Document backend returned an error"

    def __init__(self, status: int, detail: str = "") -> None:
        """Stores the HTTP status and the error detail from the response."""
        self.status = status
        self.detail = detail
        super().__init__(f"Document backend HTTP {status}: {detail}")


class DocumentTooLongError(DocumentError):
    """The extracted text exceeds the maximum allowed length."""

    code: ClassVar[str] = "document_too_long"
    public_message: ClassVar[str] = "Document text is too long"
