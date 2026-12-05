# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for turning off adding the bot to groups."""

import logging

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.methods import GetMe, SetMySettings

from bot_obormot.app.groups import forbid_groups
from tests.support.dispatcher import SETTINGS
from tests.support.telegram import FakeTelegramSession, make_bot_info


@pytest.mark.asyncio
async def test_forbid_groups_turns_off_adding_the_bot_to_groups() -> None:
    session = FakeTelegramSession(
        {GetMe: make_bot_info(can_join_groups=True), SetMySettings: True}
    )
    expected = [False]
    await forbid_groups(Bot(token=SETTINGS.BOT_TOKEN, session=session))

    assert [
        request.can_join_groups
        for request in session.requests
        if isinstance(request, SetMySettings)
    ] == expected, "the bot did not turn off adding it to groups"


@pytest.mark.asyncio
async def test_forbid_groups_keeps_the_settings_when_groups_are_already_forbidden() -> (
    None
):
    session = FakeTelegramSession({GetMe: make_bot_info(can_join_groups=False)})
    expected_empty: list[SetMySettings] = []
    await forbid_groups(Bot(token=SETTINGS.BOT_TOKEN, session=session))

    assert [
        request for request in session.requests if isinstance(request, SetMySettings)
    ] == expected_empty, "the bot changed settings that were already right"


@pytest.mark.asyncio
async def test_forbid_groups_logs_that_adding_to_groups_is_turned_off(
    caplog: pytest.LogCaptureFixture,
) -> None:
    session = FakeTelegramSession(
        {GetMe: make_bot_info(can_join_groups=True), SetMySettings: True}
    )
    expected = "Adding the bot to groups is turned off"
    with caplog.at_level(logging.INFO, logger="bot_obormot.main"):
        await forbid_groups(Bot(token=SETTINGS.BOT_TOKEN, session=session))

    assert expected in caplog.messages, "the change of the setting was not logged"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "error"),
    [
        (GetMe, TelegramNetworkError(GetMe(), "Request timeout error")),
        (
            SetMySettings,
            TelegramBadRequest(SetMySettings(), "Bad Request: method not found"),
        ),
    ],
)
async def test_forbid_groups_warns_when_telegram_fails(
    caplog: pytest.LogCaptureFixture,
    method: type[GetMe | SetMySettings],
    error: Exception,
) -> None:
    session = FakeTelegramSession(
        {GetMe: make_bot_info(can_join_groups=True), SetMySettings: True},
        failures={method: error},
    )
    expected = [
        (
            "bot_obormot.main",
            logging.WARNING,
            f"Could not turn off adding the bot to groups: {error}",
        )
    ]
    with caplog.at_level(logging.WARNING, logger="bot_obormot.main"):
        await forbid_groups(Bot(token=SETTINGS.BOT_TOKEN, session=session))

    assert caplog.record_tuples == expected, "a Telegram failure was not a warning"
