# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the dispatcher configuration of middleware and routers."""

import asyncio

import pytest
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import GetMe, SetMySettings
from aiogram.types import Chat, MessageGenerationStopped, Update

from bot_obormot.app.routers import configure_dispatcher
from tests.support.chat_handler import RecordingAggregator
from tests.support.dispatcher import SETTINGS, USER_ID, AccessDatabase
from tests.support.telegram import (
    FakeTelegramSession,
    make_bot_info,
    make_message,
    make_update,
)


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


def test_configured_dispatcher_receives_stopped_generations(
    dispatcher: Dispatcher,
) -> None:
    update_type = "stopped_message_generation"
    assert update_type in dispatcher.resolve_used_update_types(), (
        "the bot does not ask Telegram for stopped generations"
    )


@pytest.mark.asyncio
async def test_configured_dispatcher_checks_access_of_a_stopped_generation(
    dispatcher: Dispatcher,
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    access_database: AccessDatabase,
) -> None:
    _, bot, _ = dispatcher_runtime
    await dispatcher.feed_update(
        bot,
        Update(
            update_id=61,
            stopped_message_generation=MessageGenerationStopped(
                chat=Chat(id=USER_ID, type="private"), draft_id=3917
            ),
        ),
    )
    expected = 1
    assert access_database.scenario.lookups == expected, "access was not checked"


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


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
async def test_configured_dispatcher_forbids_groups_at_startup(
    dispatcher: Dispatcher,
) -> None:
    session = FakeTelegramSession(
        {GetMe: make_bot_info(can_join_groups=True), SetMySettings: True}
    )
    expected = [False]
    await dispatcher.emit_startup(
        bot=Bot(token=SETTINGS.BOT_TOKEN, session=session), **dispatcher.workflow_data
    )

    assert [
        request.can_join_groups
        for request in session.requests
        if isinstance(request, SetMySettings)
    ] == expected, "the startup did not forbid adding the bot to groups"
