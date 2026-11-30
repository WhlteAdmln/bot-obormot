# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for chat reporting."""

import logging

import pytest
from aiogram import Bot
from aiogram.client.default import Default
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import EditMessageText, SendMessage
from aiogram.types import Message

from bot_obormot.services.chat import reporting
from tests.support.chat_streaming import FakeReplyMessage, bad_request, network_error
from tests.support.dispatcher import sent_texts
from tests.support.settings import make_settings
from tests.support.telegram import FakeTelegramSession, make_message


@pytest.mark.asyncio
async def test_reporting_answers_when_no_status_and_logs_send_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    message = FakeReplyMessage(failures=[RuntimeError("telegram unavailable")])
    with caplog.at_level(logging.ERROR, logger=reporting.logger.name):
        await reporting.report_error(message, None, "ошибка")

    send_warning = "Could not send error message"
    assert send_warning in caplog.text, "the send failure was not logged"


@pytest.mark.asyncio
async def test_reporting_uses_safe_edit_when_status_exists(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[tuple[object, str]] = []

    async def fake_safe_edit(message: object, text: str) -> None:
        captured.append((message, text))

    monkeypatch.setattr(reporting, "safe_edit", fake_safe_edit)
    message = object()
    status = object()

    await reporting.report_error(message, status, "ошибка")
    assert captured == [(status, "ошибка")], "the status was not edited safely"


def bind_status(session: FakeTelegramSession, message_id: int) -> Message:
    """Return a status message bound to a bot that uses the fake session."""
    bot = Bot(token=make_settings().BOT_TOKEN, session=session)
    return make_message(message_id=message_id, chat_id=314, text="Думаю…").as_(bot)


def edited_requests(session: FakeTelegramSession) -> list[EditMessageText]:
    """Return every EditMessageText request of the fake session."""
    return [
        request for request in session.requests if isinstance(request, EditMessageText)
    ]


@pytest.mark.asyncio
async def test_safe_edit_sends_html_parse_mode_by_default() -> None:
    session = FakeTelegramSession({EditMessageText: True})
    status = bind_status(session, 17)
    text = "<b>Готово</b>, 3 файла"

    await reporting.safe_edit(status, text)
    (request,) = edited_requests(session)
    assert request.parse_mode == ParseMode.HTML, "the edit did not use HTML formatting"


@pytest.mark.asyncio
async def test_safe_edit_omits_parse_mode_when_none() -> None:
    session = FakeTelegramSession({EditMessageText: True})
    status = bind_status(session, 23)
    text = "a < b & c > d"

    await reporting.safe_edit(status, text, parse_mode=None)
    (request,) = edited_requests(session)
    assert isinstance(request.parse_mode, Default), "the edit set a parse mode"


@pytest.mark.asyncio
async def test_safe_edit_ignores_message_not_modified() -> None:
    description = (
        "Bad Request: Message is not modified: specified new message content and "
        "reply markup are exactly the same"
    )
    session = FakeTelegramSession(failures={EditMessageText: bad_request(description)})
    status = bind_status(session, 41)
    text = "Без изменений №5"

    await reporting.safe_edit(status, text)
    texts = [request.text for request in edited_requests(session)]
    assert texts == [text], "the unchanged edit was not attempted exactly once"


@pytest.mark.asyncio
async def test_safe_edit_reraises_other_bad_requests() -> None:
    description = "Bad Request: message to edit not found"
    session = FakeTelegramSession(failures={EditMessageText: bad_request(description)})
    status = bind_status(session, 58)
    text = "Пропало?"

    with pytest.raises(TelegramBadRequest) as error:
        await reporting.safe_edit(status, text)
    assert description in str(error.value), "a different error was raised"


@pytest.mark.asyncio
async def test_report_error_logs_failed_status_edit(
    caplog: pytest.LogCaptureFixture,
) -> None:
    session = FakeTelegramSession(failures={EditMessageText: network_error()})
    status = bind_status(session, 66)
    message = FakeReplyMessage(text="Сделай отчёт")
    text = "Сервер недоступен"

    with caplog.at_level(logging.ERROR, logger=reporting.logger.name):
        await reporting.report_error(message, status, text)
    edit_warning = "Could not edit status message"
    assert edit_warning in caplog.text, "the edit failure was not logged"


@pytest.mark.asyncio
async def test_report_error_sends_text_when_no_status() -> None:
    session = FakeTelegramSession({SendMessage: make_message(message_id=90)})
    message = bind_status(session, 89)
    text = "Не удалось: таймаут 30 с"

    await reporting.report_error(message, None, text)
    assert sent_texts(session) == [text], "the error text was not sent"
