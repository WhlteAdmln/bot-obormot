# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for database schema."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import aiosqlite
import pytest

from bot_obormot.services.database.connection import open_connection
from bot_obormot.services.database.schema import create_schema


@asynccontextmanager
async def _connection(path: str) -> AsyncIterator[aiosqlite.Connection]:
    connection = await open_connection(path)
    try:
        yield connection
    finally:
        await connection.close()


@pytest.mark.asyncio
async def test_create_schema_is_idempotent() -> None:
    expected_tables = {
        "messages",
        "user_settings",
        "user_history_limits",
        "admins",
        "app_migrations",
        "message_media",
        "blocked_users",
        "bot_texts",
    }
    async with aiosqlite.connect(":memory:") as connection:
        await create_schema(connection)
        await create_schema(connection)
        cursor = await connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
        tables = {row[0] for row in await cursor.fetchall()}
    assert expected_tables <= tables, "a second schema run lost a table"


@pytest.mark.asyncio
async def test_open_connection_sets_the_row_factory() -> None:
    async with _connection(":memory:") as connection:
        row_factory = connection.row_factory
    assert row_factory is aiosqlite.Row, "the connection does not return Row objects"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("pragma", "expected_number"),
    [("foreign_keys", 1), ("busy_timeout", 5000)],
)
async def test_open_connection_applies_existing_sqlite_pragmas(
    pragma: str,
    expected_number: int,
) -> None:
    async with _connection(":memory:") as connection:
        cursor = await connection.execute(f"PRAGMA {pragma}")
        row = await cursor.fetchone()
    value = None if row is None else row[0]
    assert value == expected_number, f"the {pragma} pragma has another value"
