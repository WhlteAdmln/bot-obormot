# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Repository for the texts that the bot set in Telegram."""

import aiosqlite


async def get_text(connection: aiosqlite.Connection, kind: str) -> str | None:
    """Returns the last text of the kind that the bot set, if any."""
    cursor = await connection.execute(
        "SELECT text FROM bot_texts WHERE kind = ?",
        (kind,),
    )
    row = await cursor.fetchone()
    return row["text"] if row else None


async def set_text(connection: aiosqlite.Connection, kind: str, text: str) -> None:
    """Stores the text of the kind that the bot set."""
    await connection.execute(
        """
        INSERT INTO bot_texts(kind, text)
        VALUES (?, ?)
        ON CONFLICT(kind)
        DO UPDATE SET text = excluded.text
        """,
        (kind, text),
    )
    await connection.commit()
