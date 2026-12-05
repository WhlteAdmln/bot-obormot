# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for errors handler."""

import logging

import pytest

from bot_obormot.errors import (
    DocumentAPIError,
    DocumentEmptyError,
    DocumentResponseError,
    LLMAPIError,
    MediaError,
    TranscriptionAPIError,
    TranscriptionEmptyAudioError,
    TranscriptionError,
)
from bot_obormot.services.chat.errors import catalog
from bot_obormot.services.chat.errors import handler as chat_error_handler


def _capture_reports(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Replace the error reporter and collect the reported texts."""
    captured: list[str] = []

    async def fake_report(_message: object, text: str) -> None:
        captured.append(text)

    monkeypatch.setattr(chat_error_handler, "report_error", fake_report)
    return captured


def _rule_index(error_type: type[Exception]) -> int:
    """Return the position of the rule for an error type."""
    return catalog.CHAT_ERROR_RULES.index(
        next(rule for rule in catalog.CHAT_ERROR_RULES if rule.error_type is error_type)
    )


@pytest.mark.asyncio
async def test_chat_error_handler_uses_specific_subclass_rule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[tuple[object, str]] = []

    async def fake_report(message: object, text: str) -> None:
        captured.append((message, text))

    monkeypatch.setattr(chat_error_handler, "report_error", fake_report)
    message = object()

    await chat_error_handler.handle_chat_error(
        message,
        88,
        TranscriptionEmptyAudioError(),
    )

    expected = [
        (
            message,
            (
                "🎤 Не удалось распознать речь. "
                "Попробуй записать голосовое сообщение ещё раз."
            ),
        )
    ]
    assert captured == expected, "the subclass rule was not used"


def test_chat_error_rules_list_the_subclass_before_its_parent() -> None:
    subclass_index = _rule_index(TranscriptionEmptyAudioError)
    parent_index = _rule_index(TranscriptionError)
    assert subclass_index < parent_index, "the parent rule shadows the subclass"


@pytest.mark.asyncio
async def test_chat_error_handler_reports_document_api_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = _capture_reports(monkeypatch)
    error = DocumentAPIError(503, "upstream unavailable")

    await chat_error_handler.handle_chat_error(object(), 909, error)

    expected = [
        (
            "⚠️ Не удалось обработать документ. "
            "Проверь его формат или попробуй другой файл."
        )
    ]
    assert captured == expected, "the document error text differs"


@pytest.mark.asyncio
async def test_chat_error_handler_preserves_api_error_log_fields(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _capture_reports(monkeypatch)
    error = DocumentAPIError(502, "bad gateway")

    with caplog.at_level(logging.ERROR, logger=chat_error_handler.logger.name):
        await chat_error_handler.handle_chat_error(object(), 707, error)

    api_error_line = "Document backend API error for user_id=707: HTTP 502, bad gateway"
    assert api_error_line in caplog.text, "the API error fields are not logged"


@pytest.mark.asyncio
async def test_chat_error_handler_logs_an_empty_document_as_info(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _capture_reports(monkeypatch)
    error = DocumentEmptyError("Document contains no extractable text")
    with caplog.at_level(logging.INFO, logger=chat_error_handler.logger.name):
        await chat_error_handler.handle_chat_error(object(), 4242, error)
    expected = [(logging.INFO, "Document without extractable text from user_id=4242")]
    actual = [(record.levelno, record.getMessage()) for record in caplog.records]
    assert actual == expected, "the empty document was not logged as info only"


@pytest.mark.asyncio
async def test_chat_error_handler_logs_an_invalid_document_response(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _capture_reports(monkeypatch)
    error = DocumentResponseError("Document backend returned invalid JSON")
    with caplog.at_level(logging.ERROR, logger=chat_error_handler.logger.name):
        await chat_error_handler.handle_chat_error(object(), 515, error)
    line = (
        "Document backend returned an invalid response for user_id=515: "
        "Document backend returned invalid JSON"
    )
    assert line in caplog.text, "the invalid response is not logged with its reason"


@pytest.mark.asyncio
async def test_chat_error_handler_logs_transcription_api_error_fields(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _capture_reports(monkeypatch)
    error = TranscriptionAPIError(429, "asr quota spent")

    with caplog.at_level(logging.ERROR, logger=chat_error_handler.logger.name):
        await chat_error_handler.handle_chat_error(object(), 613, error)

    api_error_line = (
        "Transcription backend API error for user_id=613: HTTP 429, asr quota spent"
    )
    assert api_error_line in caplog.text, "the transcription API fields are not logged"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "escaped_body"),
    [
        (
            TranscriptionAPIError(502, "sensitive\ntranscription response"),
            r"sensitive\ntranscription response",
        ),
        (LLMAPIError(503, "sensitive\nllm response"), r"sensitive\nllm response"),
    ],
)
async def test_chat_error_handler_logs_escaped_error_bodies(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    escaped_body: str,
) -> None:
    _capture_reports(monkeypatch)

    with caplog.at_level(logging.ERROR, logger=chat_error_handler.logger.name):
        await chat_error_handler.handle_chat_error(object(), 909, error)

    assert escaped_body in caplog.text, "the escaped error body is not logged"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "raw_body"),
    [
        (
            TranscriptionAPIError(500, "secret\ntranscription body"),
            "secret\ntranscription body",
        ),
        (LLMAPIError(500, "secret\nllm body"), "secret\nllm body"),
    ],
)
async def test_chat_error_handler_sanitizes_backend_and_llm_error_bodies(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    raw_body: str,
) -> None:
    _capture_reports(monkeypatch)

    with caplog.at_level(logging.ERROR, logger=chat_error_handler.logger.name):
        await chat_error_handler.handle_chat_error(object(), 808, error)

    assert raw_body not in caplog.text, "a raw error body was logged"


@pytest.mark.asyncio
async def test_chat_error_handler_formats_media_error_and_unknown_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = _capture_reports(monkeypatch)

    await chat_error_handler.handle_chat_error(object(), 1, MediaError("bad media"))
    await chat_error_handler.handle_chat_error(object(), 1, ValueError("unknown"))

    expected = [
        "⚠️ bad media",
        "❌ Произошла непредвиденная ошибка. Попробуй ещё раз.",
    ]
    assert captured == expected, "the media or fallback text differs"
