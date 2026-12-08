# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the deletion of Telegram messages in batches."""

import logging

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import DeleteMessage, DeleteMessages

from bot_obormot.services.telegram.deletion import delete_messages
from tests.support.settings import make_settings
from tests.support.telegram import FakeTelegramSession, deleted_messages


@pytest.mark.asyncio
async def test_deletes_the_messages_with_one_request() -> None:
    session = FakeTelegramSession({DeleteMessages: True})
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        await delete_messages(
            bot, 418273, {305: "status message", 311: "welcome", 297: "reply"}
        )
    expected = [DeleteMessages]
    assert [type(request) for request in session.requests] == expected, (
        "the messages were not deleted with one request"
    )


@pytest.mark.asyncio
async def test_deletes_the_messages_in_the_given_chat_and_order() -> None:
    session = FakeTelegramSession({DeleteMessages: True})
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        await delete_messages(bot, 590172, {88: "старое", 71: "новое"})
    expected = [(590172, 88), (590172, 71)]
    assert deleted_messages(session) == expected, "wrong messages were deleted"


@pytest.mark.asyncio
async def test_splits_the_messages_into_requests_of_one_hundred() -> None:
    session = FakeTelegramSession({DeleteMessages: True})
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        await delete_messages(
            bot, 230981, dict.fromkeys(range(1200, 1405), "temporary message")
        )
    expected = [100, 100, 5]
    assert [
        len(request.message_ids)
        for request in session.requests
        if isinstance(request, DeleteMessages)
    ] == expected, "the requests exceed the limit of one hundred messages"


@pytest.mark.asyncio
async def test_sends_no_request_without_messages() -> None:
    session = FakeTelegramSession({DeleteMessages: True})
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        await delete_messages(bot, 761530, {})
    expected_empty: list[object] = []
    assert session.requests == expected_empty, "a request was sent for no messages"


@pytest.mark.asyncio
async def test_deletes_the_messages_one_by_one_after_a_rejected_batch() -> None:
    session = FakeTelegramSession(
        {DeleteMessage: True},
        failures={
            DeleteMessages: TelegramBadRequest(
                DeleteMessages(chat_id=834016, message_ids=[64, 59]),
                "message can't be deleted",
            )
        },
    )
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        await delete_messages(bot, 834016, {64: "prompt", 59: "prompt"})
    expected = [64, 59]
    assert [
        request.message_id
        for request in session.requests
        if isinstance(request, DeleteMessage)
    ] == expected, "the rejected batch was not deleted message by message"


@pytest.mark.asyncio
async def test_tries_every_message_after_a_failed_deletion() -> None:
    error = TelegramBadRequest(
        DeleteMessage(chat_id=129057, message_id=12), "message to delete not found"
    )
    session = FakeTelegramSession(
        failures={DeleteMessages: error, DeleteMessage: error}
    )
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        await delete_messages(bot, 129057, {12: "reply", 19: "reply", 23: "reply"})
    expected = [12, 19, 23]
    assert [
        request.message_id
        for request in session.requests
        if isinstance(request, DeleteMessage)
    ] == expected, "a failed deletion stopped the others"


@pytest.mark.asyncio
async def test_logs_every_message_that_could_not_be_deleted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    error = TelegramBadRequest(
        DeleteMessage(chat_id=407713, message_id=6), "message can't be deleted"
    )
    session = FakeTelegramSession(
        failures={DeleteMessages: error, DeleteMessage: error}
    )
    expected = [
        "Failed to delete temporary message 6 in chat 407713",
        "Failed to delete prompt setup flow message 9 in chat 407713",
    ]
    with caplog.at_level(logging.WARNING, logger="bot_obormot.services.telegram"):
        async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
            await delete_messages(
                bot, 407713, {6: "temporary message", 9: "prompt setup flow message"}
            )
    assert caplog.messages == expected, "a failed deletion was not logged"
