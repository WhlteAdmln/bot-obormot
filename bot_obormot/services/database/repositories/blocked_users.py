# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Repository for user blocks."""

from enum import Enum

import aiosqlite


class UserBlock(Enum):
    """Outcome of blocking a user, which an administrator role prevents."""

    BLOCKED = "blocked"
    EXISTING = "existing"
    PROTECTED = "protected"


async def get_blocked_ids(connection: aiosqlite.Connection) -> set[int]:
    """Returns the IDs of all blocked users."""
    cursor = await connection.execute("SELECT user_id FROM blocked_users")
    rows = await cursor.fetchall()
    return {row["user_id"] for row in rows}


async def block_user(connection: aiosqlite.Connection, user_id: int) -> UserBlock:
    """Blocks a user unless the user is an administrator, in one transaction."""
    cursor = await connection.execute(
        """
        INSERT OR IGNORE INTO blocked_users(user_id)
        SELECT ?
        WHERE NOT EXISTS (SELECT 1 FROM admins WHERE user_id = ?)
        """,
        (user_id, user_id),
    )
    outcome = UserBlock.BLOCKED
    if cursor.rowcount == 0:
        admin = await connection.execute(
            "SELECT 1 FROM admins WHERE user_id = ?", (user_id,)
        )
        outcome = UserBlock.PROTECTED if await admin.fetchone() else UserBlock.EXISTING
    await connection.commit()
    return outcome


async def unblock_user(connection: aiosqlite.Connection, user_id: int) -> bool:
    """Unblocks a user; returns False if the user was not blocked."""
    cursor = await connection.execute(
        "DELETE FROM blocked_users WHERE user_id = ?", (user_id,)
    )
    await connection.commit()
    return cursor.rowcount > 0
