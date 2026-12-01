# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Base exception types shared by all bot services."""

from typing import ClassVar


class AppError(Exception):
    """Base class for all application errors of the bot.

    Every concrete subclass declares a unique machine-readable ``code``.
    The text for the end user is chosen by the outer layer from ``code``; for
    the chat it lives only in ``bot_obormot.services.chat.errors.texts``. The string
    form of an exception carries the internal detail and is meant for logs.
    """

    code: ClassVar[str] = "app_error"


class ValidationError(AppError):
    """Input validation failed."""

    code: ClassVar[str] = "validation_error"


class InputTooLongError(ValidationError):
    """The user message exceeds the maximum allowed length."""

    code: ClassVar[str] = "input_too_long"


class DatabaseError(AppError):
    """A SQLite or database operation failed."""

    code: ClassVar[str] = "database_error"


class MediaError(AppError):
    """Media processing or storage failed."""

    code: ClassVar[str] = "media_error"
