# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the per-chat command menu."""

import pytest
from aiogram import Bot
from aiogram.methods import SetMyCommands
from aiogram.types import BotCommandScopeChat

from bot_obormot.services.telegram import menu
from tests.support.settings import make_settings
from tests.support.telegram import FakeTelegramSession


def test_commands_of_a_supervisor_without_the_administrator_role_skip_bans() -> None:
    ban = "ban"
    names = [
        command.command for command in menu.commands(is_admin=False, is_supervisor=True)
    ]
    assert ban not in names, "the supervisor menu shows bans without the role"


@pytest.mark.asyncio
async def test_publish_scopes_the_menu_to_the_given_chat() -> None:
    chat_id = 640218357
    session = FakeTelegramSession({SetMyCommands: True})
    async with Bot(token=make_settings().BOT_TOKEN, session=session) as bot:
        await menu.publish(bot, chat_id, is_admin=True, is_supervisor=False)
    scopes = [
        request.scope
        for request in session.requests
        if isinstance(request, SetMyCommands)
    ]
    expected_scopes = [BotCommandScopeChat(chat_id=chat_id)]
    assert scopes == expected_scopes, "the menu went to another chat"
