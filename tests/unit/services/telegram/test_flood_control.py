# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the repeat of Telegram requests after flood control."""

import logging
from typing import Any

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.methods import (
    SendChatAction,
    SendMessage,
    SendMessageDraft,
    SendRichMessageDraft,
    TelegramMethod,
)
from aiogram.types import InputRichMessage

from bot_obormot.services.telegram.flood_control import FloodControlMiddleware
from tests.support.clock import FakeSleep
from tests.support.settings import make_settings
from tests.support.telegram import FakeTelegramSession, make_message


async def _call(
    session: FakeTelegramSession, sleep: FakeSleep, method: TelegramMethod[Any]
) -> object:
    session.middleware(FloodControlMiddleware(sleep=sleep))
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        return await bot(method)


@pytest.mark.asyncio
async def test_returns_the_answer_after_flood_control() -> None:
    response = make_message(message_id=31, chat_id=812, text="Доставлено")
    session = FakeTelegramSession({SendMessage: response}, floods={SendMessage: [3]})

    result = await _call(session, FakeSleep(), SendMessage(chat_id=812, text="Ответ"))

    assert result == response, "the repeated request did not return the answer"


@pytest.mark.asyncio
async def test_waits_the_seconds_that_telegram_asks_for() -> None:
    response = make_message(message_id=44, chat_id=-1007, text="Ок")
    session = FakeTelegramSession({SendMessage: response}, floods={SendMessage: [4, 7]})
    sleep = FakeSleep()

    await _call(session, sleep, SendMessage(chat_id=-1007, text="Подожди"))

    expected = [4, 7]
    assert sleep.delays == expected, "the waits differ from the flood control answers"


@pytest.mark.asyncio
async def test_waits_thirty_seconds_in_total() -> None:
    response = make_message(message_id=58, chat_id=290, text="Успел")
    session = FakeTelegramSession(
        {SendMessage: response}, floods={SendMessage: [12, 18]}
    )

    result = await _call(session, FakeSleep(), SendMessage(chat_id=290, text="Ждём"))

    assert result == response, "a total wait of thirty seconds was not allowed"


@pytest.mark.asyncio
async def test_raises_flood_control_after_two_repeats() -> None:
    response = make_message(message_id=65, chat_id=377, text="Никогда")
    session = FakeTelegramSession(
        {SendMessage: response}, floods={SendMessage: [1, 2, 5]}
    )

    expected = 5
    with pytest.raises(TelegramRetryAfter) as caught:
        await _call(session, FakeSleep(), SendMessage(chat_id=377, text="Снова"))

    assert caught.value.retry_after == expected, "the third flood control was hidden"


@pytest.mark.asyncio
async def test_sends_the_request_three_times_at_most() -> None:
    response = make_message(message_id=71, chat_id=905, text="Тишина")
    session = FakeTelegramSession(
        {SendMessage: response}, floods={SendMessage: [2, 1, 3, 1]}
    )
    expected = 3
    with pytest.raises(TelegramRetryAfter):
        await _call(session, FakeSleep(), SendMessage(chat_id=905, text="Ещё"))

    assert len(session.requests) == expected, "the request was not sent three times"


@pytest.mark.asyncio
async def test_does_not_wait_longer_than_thirty_seconds() -> None:
    response = make_message(message_id=83, chat_id=416, text="Долго")
    session = FakeTelegramSession({SendMessage: response}, floods={SendMessage: [31]})
    sleep = FakeSleep()
    expected_empty: list[float] = []
    with pytest.raises(TelegramRetryAfter):
        await _call(session, sleep, SendMessage(chat_id=416, text="Минута"))

    assert sleep.delays == expected_empty, "a wait over thirty seconds was started"


@pytest.mark.asyncio
async def test_stops_when_the_total_wait_passes_thirty_seconds() -> None:
    response = make_message(message_id=97, chat_id=538, text="Почти")
    session = FakeTelegramSession(
        {SendMessage: response}, floods={SendMessage: [20, 11]}
    )
    sleep = FakeSleep()
    with pytest.raises(TelegramRetryAfter):
        await _call(session, sleep, SendMessage(chat_id=538, text="Перебор"))

    expected = [20]
    assert sleep.delays == expected, "a wait past thirty seconds in total was started"


@pytest.mark.parametrize(
    "method",
    [
        SendChatAction(chat_id=127, action="typing"),
        SendMessageDraft(chat_id=127, draft_id=5, text="Черновик"),
        SendRichMessageDraft(
            chat_id=127,
            draft_id=9,
            rich_message=InputRichMessage(markdown="**Набросок**"),
        ),
    ],
)
@pytest.mark.asyncio
async def test_does_not_repeat_drafts_and_chat_actions(
    method: TelegramMethod[Any],
) -> None:
    session = FakeTelegramSession({type(method): True}, floods={type(method): [6]})
    sleep = FakeSleep()
    expected_empty: list[float] = []
    with pytest.raises(TelegramRetryAfter):
        await _call(session, sleep, method)

    assert sleep.delays == expected_empty, "a draft or chat action was repeated"


@pytest.mark.asyncio
async def test_does_not_wait_after_another_telegram_error() -> None:
    method = SendMessage(chat_id=661, text="Сломано")
    error = TelegramBadRequest(method=method, message="Bad Request: chat not found")
    session = FakeTelegramSession(failures={SendMessage: error})
    sleep = FakeSleep()
    expected_empty: list[float] = []
    with pytest.raises(TelegramBadRequest):
        await _call(session, sleep, method)

    assert sleep.delays == expected_empty, "another Telegram error started a wait"


@pytest.mark.asyncio
async def test_logs_the_method_and_the_seconds_of_every_wait(
    caplog: pytest.LogCaptureFixture,
) -> None:
    response = make_message(message_id=102, chat_id=744, text="Записано")
    session = FakeTelegramSession({SendMessage: response}, floods={SendMessage: [9]})
    expected = "Telegram flood control delays sendMessage by 9 seconds"
    with caplog.at_level(logging.WARNING, logger="bot_obormot.services.telegram"):
        await _call(session, FakeSleep(), SendMessage(chat_id=744, text="Лог"))

    assert expected in caplog.messages, "the wait was not logged as a warning"
