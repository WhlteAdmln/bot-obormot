# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the dispatcher configuration of middleware and routers."""

import asyncio

import pytest
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from bot_obormot.app.routers import configure_dispatcher
from tests.support.chat_handler import RecordingAggregator
from tests.support.dispatcher import SETTINGS, USER_ID, AccessDatabase
from tests.support.telegram import FakeTelegramSession, make_message, make_update


@pytest.fixture(name="aggregator")
def fixture_aggregator() -> RecordingAggregator:
    """Record the texts registered for aggregation, each as a continuation."""
    aggregator = RecordingAggregator([])
    aggregator.result = None
    return aggregator


@pytest.fixture(name="dispatcher")
def fixture_dispatcher(aggregator: RecordingAggregator) -> Dispatcher:
    """Create a configured dispatcher that aggregates through the recorder."""
    return configure_dispatcher(
        Dispatcher(storage=MemoryStorage()),
        SETTINGS,
        message_aggregator=aggregator,
    )


@pytest.mark.asyncio
async def test_configured_dispatcher_registers_text_parts_in_arrival_order(
    dispatcher: Dispatcher,
    aggregator: RecordingAggregator,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    access_database: AccessDatabase,
) -> None:
    long_part = ("Длинная часть, строка девять; " * 140)[:4080]
    short_part = ("хвост сообщения 17 " * 70)[:1159]
    access_database.scenario.overtaken = True
    _, bot, _ = dispatcher_runtime
    await asyncio.gather(
        dispatcher.feed_update(
            bot,
            make_update(
                update_id=51,
                message=make_message(
                    message_id=71, chat_id=USER_ID, user_id=USER_ID, text=long_part
                ),
            ),
        ),
        dispatcher.feed_update(
            bot,
            make_update(
                update_id=52,
                message=make_message(
                    message_id=72, chat_id=USER_ID, user_id=USER_ID, text=short_part
                ),
            ),
        ),
    )
    expected = [long_part, short_part]
    assert aggregator.texts == expected, "a later part reached the aggregator first"
