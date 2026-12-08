# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the repository of the texts that the bot set in Telegram."""

import aiosqlite
import pytest

from bot_obormot.services.database import Database
from bot_obormot.services.database.repositories import bot_texts


@pytest.fixture(name="connection")
def fixture_connection(test_db: Database) -> aiosqlite.Connection:
    """Return the open connection of the test database."""
    if test_db.connection is None:
        message = "the test database has no open connection"
        raise RuntimeError(message)
    return test_db.connection


@pytest.mark.asyncio
async def test_get_text_returns_none_without_a_text(
    connection: aiosqlite.Connection,
) -> None:
    kind = "description"
    text = await bot_texts.get_text(connection, kind)
    assert text is None, "a new database holds a bot text"


@pytest.mark.asyncio
async def test_set_text_stores_the_text(connection: aiosqlite.Connection) -> None:
    kind = "short description"
    expected = "💬 Чат с моделью: текст, видео"
    await bot_texts.set_text(connection, kind, expected)
    text = await bot_texts.get_text(connection, kind)
    assert text == expected, "the stored bot text differs from the one set"


@pytest.mark.asyncio
async def test_set_text_replaces_the_previous_text(
    connection: aiosqlite.Connection,
) -> None:
    kind = "description"
    expected = "Новое описание с документами"
    await bot_texts.set_text(connection, kind, "Старое описание без документов")
    await bot_texts.set_text(connection, kind, expected)
    text = await bot_texts.get_text(connection, kind)
    assert text == expected, "the bot text kept its previous value"


@pytest.mark.asyncio
async def test_set_text_keeps_the_text_of_another_kind(
    connection: aiosqlite.Connection,
) -> None:
    expected = "Описание, которое бот поставил раньше"
    await bot_texts.set_text(connection, "description", expected)
    await bot_texts.set_text(connection, "short description", "Короткое описание")
    text = await bot_texts.get_text(connection, "description")
    assert text == expected, "setting one kind changed another kind"
