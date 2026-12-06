# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Repository for regular administrators (excluding the supervisor)."""

from enum import Enum

import aiosqlite


class AdminAddition(Enum):
    """Outcome of adding an administrator, which a block of the user prevents."""

    ADDED = "added"
    EXISTING = "existing"
    BLOCKED = "blocked"


async def get_admin_ids(connection: aiosqlite.Connection) -> set[int]:
    """Returns the IDs of all regular administrators."""
    cursor = await connection.execute(
        """
        SELECT user_id
        FROM admins
        ORDER BY user_id
        """
    )
    rows = await cursor.fetchall()
    return {row["user_id"] for row in rows}


async def add_admin(
    connection: aiosqlite.Connection,
    user_id: int,
) -> AdminAddition:
    """Adds an administrator unless the user is blocked, in one transaction."""
    cursor = await connection.execute(
        """
        INSERT OR IGNORE INTO admins(user_id)
        SELECT ?
        WHERE NOT EXISTS (SELECT 1 FROM blocked_users WHERE user_id = ?)
        """,
        (user_id, user_id),
    )
    outcome = AdminAddition.ADDED
    if cursor.rowcount == 0:
        blocked = await connection.execute(
            "SELECT 1 FROM blocked_users WHERE user_id = ?", (user_id,)
        )
        outcome = (
            AdminAddition.BLOCKED
            if await blocked.fetchone()
            else AdminAddition.EXISTING
        )
    await connection.commit()
    return outcome


async def remove_admin(
    connection: aiosqlite.Connection,
    user_id: int,
) -> bool:
    """Removes an administrator; returns False if the user was not one."""
    cursor = await connection.execute(
        """
        DELETE FROM admins
        WHERE user_id = ?
        """,
        (user_id,),
    )
    await connection.commit()
    return cursor.rowcount > 0
