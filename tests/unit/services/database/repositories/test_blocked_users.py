# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for repositories blocked_users."""

import pytest

from bot_obormot.services.database import Database, UserBlock
from bot_obormot.services.database.repositories import admins, blocked_users


@pytest.mark.asyncio
async def test_block_user_reports_a_new_block(test_db: Database) -> None:
    user_id = 818283
    blocked = await blocked_users.block_user(test_db.connection, user_id)
    assert blocked is UserBlock.BLOCKED, "a new block was not reported"


@pytest.mark.asyncio
async def test_block_user_reports_an_existing_block(test_db: Database) -> None:
    user_id = 919293
    await blocked_users.block_user(test_db.connection, user_id)
    blocked_again = await blocked_users.block_user(test_db.connection, user_id)
    assert blocked_again is UserBlock.EXISTING, "a duplicate block was reported as new"


@pytest.mark.asyncio
async def test_block_user_refuses_an_administrator(test_db: Database) -> None:
    user_id = 646566
    await admins.add_admin(test_db.connection, user_id)
    blocked = await blocked_users.block_user(test_db.connection, user_id)
    assert blocked is UserBlock.PROTECTED, "an administrator was not refused"


@pytest.mark.asyncio
async def test_block_user_keeps_an_administrator_unblocked(test_db: Database) -> None:
    user_id = -1003002001
    await admins.add_admin(test_db.connection, user_id)
    await blocked_users.block_user(test_db.connection, user_id)
    stored = await blocked_users.get_blocked_ids(test_db.connection)
    expected_empty: set[int] = set()
    assert stored == expected_empty, "an administrator was blocked"
