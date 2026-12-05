# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""One-time data migrations recorded in the app_migrations table."""

from collections.abc import Awaitable, Callable
from pathlib import PurePath

import aiosqlite

from bot_obormot.services.database.files.image_storage import is_managed_name

Migration = Callable[[aiosqlite.Connection], Awaitable[None]]


async def _reduce_media_paths(connection: aiosqlite.Connection) -> None:
    """Reduce the absolute image paths of earlier versions to the file name."""
    cursor = await connection.execute("SELECT id, file_path FROM message_media")
    for row in await cursor.fetchall():
        path = PurePath(row["file_path"])
        if path.is_absolute() and is_managed_name(path.name):
            await connection.execute(
                "UPDATE message_media SET file_path = ? WHERE id = ?",
                (path.name, row["id"]),
            )


async def _mark_animation_frames(connection: aiosqlite.Connection) -> None:
    """Add the image kind and mark the turns with several images as frames.

    Earlier versions stored several images in one turn only for the frames
    of one animation.
    """
    cursor = await connection.execute(
        "SELECT 1 FROM pragma_table_info('messages') WHERE name = 'image_kind'"
    )
    if await cursor.fetchone() is None:
        await connection.execute("""
            ALTER TABLE messages ADD COLUMN image_kind TEXT NOT NULL
                DEFAULT 'separate' CHECK(image_kind IN ('separate', 'frames'))
        """)
    await connection.execute("""
        UPDATE messages SET image_kind = 'frames'
        WHERE id IN (
            SELECT message_id FROM message_media
            GROUP BY message_id
            HAVING COUNT(*) > 1
        )
    """)


_MIGRATIONS: tuple[tuple[str, Migration], ...] = (
    ("relative_media_paths", _reduce_media_paths),
    ("animation_frame_turns", _mark_animation_frames),
)


async def apply_migrations(connection: aiosqlite.Connection) -> None:
    """Apply the pending migrations; the caller commits them."""
    for name, migration in _MIGRATIONS:
        cursor = await connection.execute(
            "SELECT 1 FROM app_migrations WHERE name = ?",
            (name,),
        )
        if await cursor.fetchone() is None:
            await migration(connection)
            await connection.execute(
                "INSERT INTO app_migrations(name) VALUES (?)",
                (name,),
            )
