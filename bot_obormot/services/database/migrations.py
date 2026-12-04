# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""One-time data migrations recorded in the app_migrations table."""

from pathlib import PurePath

import aiosqlite

from bot_obormot.services.database.files.image_storage import is_managed_name

_RELATIVE_MEDIA_PATHS = "relative_media_paths"


async def apply_migrations(connection: aiosqlite.Connection) -> None:
    """Apply the pending migrations; the caller commits them."""
    cursor = await connection.execute(
        "SELECT 1 FROM app_migrations WHERE name = ?",
        (_RELATIVE_MEDIA_PATHS,),
    )
    if await cursor.fetchone() is not None:
        return
    cursor = await connection.execute("SELECT id, file_path FROM message_media")
    for row in await cursor.fetchall():
        path = PurePath(row["file_path"])
        if path.is_absolute() and is_managed_name(path.name):
            await connection.execute(
                "UPDATE message_media SET file_path = ? WHERE id = ?",
                (path.name, row["id"]),
            )
    await connection.execute(
        "INSERT INTO app_migrations(name) VALUES (?)",
        (_RELATIVE_MEDIA_PATHS,),
    )
