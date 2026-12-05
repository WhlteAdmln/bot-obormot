# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for chat reporting."""

import logging

import pytest
from aiogram import Bot
from aiogram.methods import SendMessage

from bot_obormot.services.chat import reporting
from tests.support.chat_streaming import FakeReplyMessage
from tests.support.dispatcher import sent_texts
from tests.support.settings import make_settings
from tests.support.telegram import FakeTelegramSession, make_message


@pytest.mark.asyncio
async def test_report_error_logs_a_send_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    message = FakeReplyMessage(failures=[RuntimeError("telegram unavailable")])
    with caplog.at_level(logging.ERROR, logger=reporting.logger.name):
        await reporting.report_error(message, "ошибка")
    send_warning = "Could not send error message"
    assert send_warning in caplog.text, "the send failure was not logged"


@pytest.mark.asyncio
async def test_report_error_sends_the_text_as_a_new_message() -> None:
    session = FakeTelegramSession({SendMessage: make_message(message_id=90)})
    bot = Bot(token=make_settings().BOT_TOKEN, session=session)
    message = make_message(message_id=89, chat_id=314, text="Думаю…").as_(bot)
    text = "Не удалось: таймаут 30 с"
    await reporting.report_error(message, text)
    assert sent_texts(session) == [text], "the error text was not sent"
