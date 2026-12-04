# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for database migrations."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from bot_obormot.services.database.connection import open_connection
from bot_obormot.services.database.migrations import apply_migrations
from bot_obormot.services.database.schema import create_schema

if TYPE_CHECKING:
    import aiosqlite


@asynccontextmanager
async def _connection(path: Path) -> AsyncIterator["aiosqlite.Connection"]:
    connection = await open_connection(str(path))
    try:
        yield connection
    finally:
        await connection.close()


async def _stored_path(database: Path, legacy: str, *, runs: int) -> str:
    async with _connection(database) as connection:
        await create_schema(connection)
        for _ in range(runs):
            cursor = await connection.execute(
                "INSERT INTO messages(user_id, role, content) VALUES (?, 'user', ?)",
                (737373, "Старое фото"),
            )
            await connection.execute(
                "INSERT INTO message_media(message_id, file_path) VALUES (?, ?)",
                (cursor.lastrowid, legacy),
            )
            await apply_migrations(connection)
            await connection.commit()
        cursor = await connection.execute(
            "SELECT file_path FROM message_media ORDER BY id DESC LIMIT 1"
        )
        row = await cursor.fetchone()
    return "" if row is None else row["file_path"]


@pytest.mark.asyncio
async def test_migration_keeps_only_the_name_of_a_legacy_image(
    tmp_path: Path,
) -> None:
    name = "9c1e7a2b4d6f48a0b3c5e7f9a1b2c3d4.jpg"
    stored = await _stored_path(
        tmp_path / "legacy.db", f"/srv/old-home/images/{name}", runs=1
    )
    assert stored == name, "the legacy image path was not reduced to its name"


@pytest.mark.asyncio
async def test_migration_leaves_a_foreign_path_unchanged(tmp_path: Path) -> None:
    foreign = "/media/holiday/beach-2019.png"
    stored = await _stored_path(tmp_path / "foreign.db", foreign, runs=1)
    assert stored == foreign, "the migration rewrote a path the bot did not create"


@pytest.mark.asyncio
async def test_migration_runs_only_once(tmp_path: Path) -> None:
    late = "/opt/bot/images/0a1b2c3d4e5f60718293a4b5c6d7e8f9.jpg"
    stored = await _stored_path(tmp_path / "twice.db", late, runs=2)
    assert stored == late, "the migration ran again after it was recorded"
