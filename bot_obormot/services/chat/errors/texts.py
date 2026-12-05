# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""User-facing messages for chat processing errors."""

from collections.abc import Callable

from bot_obormot.common.validation import MAX_INPUT_TEXT_LENGTH
from bot_obormot.errors import AppError, LLMEmptyResponseError
from bot_obormot.services.documents.client import MAX_DOCUMENT_TEXT_LENGTH
from bot_obormot.services.llm.constants import FINISH_REASON_LENGTH


def _formatted_limit(limit: int) -> str:
    """Return a character limit with a readable thousands separator."""
    return f"{limit:,}".replace(",", " ")


def input_too_long(_error: Exception) -> str:
    """Returns the message for an input that exceeds the length limit."""
    return (
        "📄 Сообщение слишком длинное. Максимальный объём — "
        f"{_formatted_limit(MAX_INPUT_TEXT_LENGTH)} символов."
    )


TELEGRAM_FILE_TOO_BIG = (
    "📦 Файл слишком большой для скачивания через Telegram. "
    "Попробуй отправить файл меньшего размера."
)


def document_too_long(_error: Exception) -> str:
    """Returns the message for a document with too much text."""
    return (
        "📄 В документе слишком много текста. "
        "Максимальный объём для обработки сейчас — "
        f"{_formatted_limit(MAX_DOCUMENT_TEXT_LENGTH)} символов."
    )


DOCUMENT_TIMEOUT = (
    "⏳ Обработка документа заняла слишком много времени. Попробуй ещё раз позже."
)
DOCUMENT_NOT_CONFIGURED = "📄 Этот бот не принимает документы."
DOCUMENT_EMPTY = (
    "📄 В документе не найден текст. Если это скан, отправь страницы как изображения."
)
DOCUMENT_UNAVAILABLE = "🔌 Не удалось связаться с сервисом обработки документов."
DOCUMENT_API = (
    "⚠️ Не удалось обработать документ. Проверь его формат или попробуй другой файл."
)
TRANSCRIPTION_EMPTY_AUDIO = (
    "🎤 Не удалось распознать речь. Попробуй записать голосовое сообщение ещё раз."
)
TRANSCRIPTION_TIMEOUT = (
    "⏳ Сервис распознавания аудио не успел ответить. "
    "Попробуй отправить голосовое сообщение ещё раз."
)
TRANSCRIPTION_NOT_CONFIGURED = "🎤 Этот бот не принимает голосовые и аудиосообщения."
TRANSCRIPTION_UNAVAILABLE = "🔌 Не удалось связаться с сервисом распознавания аудио."
TRANSCRIPTION_API = (
    "⚠️ Сервис распознавания аудио вернул ошибку. Попробуй немного позже."
)
TRANSCRIPTION_ERROR = "🎤 Не удалось обработать аудио. Попробуй отправить его ещё раз."
MEDIA_ERROR_PREFIX = "⚠️ "
TELEGRAM_ERROR = (
    "📡 Не удалось получить файл от Telegram. Попробуй отправить его ещё раз."
)
LLM_TIMEOUT = "⏳ Модель слишком долго отвечает. Попробуй отправить сообщение ещё раз."
LLM_UNAVAILABLE = (
    "🔌 Не удалось связаться с языковой моделью. Проверь доступность AI-сервера."
)
LLM_API = "⚠️ Языковая модель вернула ошибку. Попробуй немного позже."
LLM_EMPTY_RESPONSE = "🤷 Модель не вернула ответ. Попробуй отправить сообщение ещё раз."
LLM_LENGTH_LIMIT = (
    "🧠 Модель израсходовала весь лимит токенов на рассуждения и не успела "
    "ответить. Попробуй упростить запрос или сообщи администратору бота."
)
LLM_CONTEXT_TOO_SMALL = (
    "🧠 Запрос не помещается в контекст модели. "
    "Сообщи администратору бота, что контекст модели слишком мал."
)
LLM_INVALID_HISTORY = (
    "💾 История диалога повреждена. "
    "Очисти её командой /history_clear и отправь сообщение ещё раз."
)
DATABASE_ERROR = (
    "💾 Возникла ошибка при работе с историей диалога. "
    "Попробуй отправить сообщение ещё раз."
)
UNEXPECTED_ERROR = "❌ Произошла непредвиденная ошибка. Попробуй ещё раз."


def llm_empty_response(error: Exception) -> str:
    """Returns the message for an empty answer, told apart by its stop reason."""
    if (
        isinstance(error, LLMEmptyResponseError)
        and error.finish_reason == FINISH_REASON_LENGTH
    ):
        return LLM_LENGTH_LIMIT
    return LLM_EMPTY_RESPONSE


def media_error(error: Exception) -> str:
    """Returns the message for a media error, which carries its own user text."""
    return MEDIA_ERROR_PREFIX + str(error)


# The only place that maps ``AppError.code`` to the text shown to the user.
# Every code declared by a subclass of ``AppError`` must have an entry here.
# Generic base codes share the unexpected-error text on purpose.
USER_TEXTS: dict[str, str | Callable[[Exception], str]] = {
    "app_error": UNEXPECTED_ERROR,
    "validation_error": UNEXPECTED_ERROR,
    "input_too_long": input_too_long,
    "database_error": DATABASE_ERROR,
    "media_error": media_error,
    "document_error": UNEXPECTED_ERROR,
    "document_not_configured": DOCUMENT_NOT_CONFIGURED,
    "document_unavailable": DOCUMENT_UNAVAILABLE,
    "document_timeout": DOCUMENT_TIMEOUT,
    "document_api_error": DOCUMENT_API,
    "document_response_error": DOCUMENT_API,
    "document_too_long": document_too_long,
    "document_empty": DOCUMENT_EMPTY,
    "llm_error": UNEXPECTED_ERROR,
    "llm_unavailable": LLM_UNAVAILABLE,
    "llm_timeout": LLM_TIMEOUT,
    "llm_api_error": LLM_API,
    "llm_empty_response": llm_empty_response,
    "llm_context_too_small": LLM_CONTEXT_TOO_SMALL,
    "llm_invalid_history": LLM_INVALID_HISTORY,
    "telegram_error": TELEGRAM_ERROR,
    "telegram_file_too_big": TELEGRAM_FILE_TOO_BIG,
    "transcription_error": TRANSCRIPTION_ERROR,
    "transcription_empty_audio": TRANSCRIPTION_EMPTY_AUDIO,
    "transcription_not_configured": TRANSCRIPTION_NOT_CONFIGURED,
    "transcription_unavailable": TRANSCRIPTION_UNAVAILABLE,
    "transcription_timeout": TRANSCRIPTION_TIMEOUT,
    "transcription_api_error": TRANSCRIPTION_API,
}


def user_text(error: Exception) -> str:
    """Returns the user-facing text for an error, chosen by its ``code``.

    Errors that are not ``AppError`` or whose code has no entry get the
    unexpected-error text.
    """
    if not isinstance(error, AppError):
        return UNEXPECTED_ERROR
    entry = USER_TEXTS.get(error.code)
    if entry is None:
        return UNEXPECTED_ERROR
    return entry(error) if callable(entry) else entry
