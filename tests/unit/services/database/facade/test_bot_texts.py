# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the bot text operations of the database facade."""

import pytest

from bot_obormot.services.database import Database


@pytest.mark.asyncio
async def test_get_bot_text_returns_none_for_a_new_database(
    test_db: Database,
) -> None:
    kind = "short description"
    text = await test_db.get_bot_text(kind)
    assert text is None, "a new database already holds a bot text"


@pytest.mark.asyncio
async def test_set_bot_text_stores_the_text(test_db: Database) -> None:
    kind = "description"
    expected = "Я умею читать документы и слушать голосовые"
    await test_db.set_bot_text(kind, expected)
    text = await test_db.get_bot_text(kind)
    assert text == expected, "the facade did not store the bot text"
