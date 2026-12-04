# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the reply to a message whose handling failed."""

import logging

import pytest
from aiogram import Bot, Dispatcher
from aiogram.methods import SetMyCommands

from bot_obormot.services.chat.errors import texts
from tests.support.dispatcher import USER_ID, AccessDatabase, feed_command, sent_texts
from tests.support.telegram import FakeTelegramSession


@pytest.mark.asyncio
async def test_replies_with_the_database_error_text_when_a_command_fails(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    access_database: AccessDatabase,
) -> None:
    access_database.scenario.failed_operation = "reset_history"
    session = await feed_command(dispatcher_runtime, USER_ID + 31, "/history_clear")
    expected = [texts.DATABASE_ERROR]
    assert sent_texts(session) == expected, "the database failure got no reply"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_replies_with_the_unexpected_error_text_when_a_command_fails(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
) -> None:
    dispatcher_runtime[2].failures[SetMyCommands] = RuntimeError("menu rejected 409")
    session = await feed_command(dispatcher_runtime, USER_ID + 32, "/start")
    expected = [texts.UNEXPECTED_ERROR]
    assert sent_texts(session) == expected, "the unexpected failure got no reply"


@pytest.mark.asyncio
async def test_logs_a_failed_command_once(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    access_database: AccessDatabase,
    caplog: pytest.LogCaptureFixture,
) -> None:
    access_database.scenario.failed_operation = "forget_user"
    with caplog.at_level(logging.ERROR):
        await feed_command(dispatcher_runtime, USER_ID + 33, "/forget_me")
    expected = 1
    assert len(caplog.records) == expected, "the failure was not logged exactly once"
