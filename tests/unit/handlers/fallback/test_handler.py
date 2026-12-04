# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for fallback handler."""

import pytest
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import (
    SendMessage,
    SetMyCommands,
)
from aiogram.types import MessageEntity

from bot_obormot.handlers.fallback.handler import create_router
from tests.support.dispatcher import SETTINGS, USER_ID, sent_texts
from tests.support.telegram import (
    FakeTelegramSession,
    make_message,
    make_update,
)


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
@pytest.mark.parametrize(
    "case",
    [
        (USER_ID + 10, "/not_registered"),
        (USER_ID + 11, "/not_registered unexpected arguments"),
    ],
)
async def test_fallback_denies_unknown_commands_through_dispatcher(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[int, str],
) -> None:
    dispatcher, bot, session = dispatcher_runtime
    user_id, command_text = case
    entity = MessageEntity(
        type="bot_command", offset=0, length=len(command_text.split()[0])
    )

    await dispatcher.feed_update(
        bot,
        make_update(
            message=make_message(user_id=user_id, text=command_text, entities=[entity])
        ),
    )

    expected_texts = ["⛔ Доступ запрещён."]
    assert sent_texts(session) == expected_texts, "access was not denied"


@pytest.mark.asyncio
@pytest.mark.usefixtures("access_database")
@pytest.mark.parametrize(
    "case",
    [
        (USER_ID + 12, "/unheard_of"),
        (USER_ID + 13, "/unheard_of with trailing words"),
    ],
)
async def test_fallback_does_not_set_commands_for_unknown_commands(
    dispatcher_runtime: tuple[Dispatcher, Bot, FakeTelegramSession],
    case: tuple[int, str],
) -> None:
    dispatcher, bot, session = dispatcher_runtime
    user_id, command_text = case
    entity = MessageEntity(
        type="bot_command", offset=0, length=len(command_text.split()[0])
    )

    await dispatcher.feed_update(
        bot,
        make_update(
            message=make_message(user_id=user_id, text=command_text, entities=[entity])
        ),
    )

    assert not any(
        isinstance(request, SetMyCommands) for request in session.requests
    ), "commands were set for an unknown command"


@pytest.mark.asyncio
async def test_fallback_ignores_slash_text_without_a_command() -> None:
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.include_router(create_router())
    session = FakeTelegramSession({SendMessage: make_message(message_id=901)})
    text = "/etc/hosts что это?"
    await dispatcher.feed_update(
        Bot(token=SETTINGS.BOT_TOKEN, session=session),
        make_update(message=make_message(user_id=USER_ID + 14, text=text)),
    )
    expected_empty: list[str] = []
    assert sent_texts(session) == expected_empty, "slash text got a fallback reply"
