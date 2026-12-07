# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the temporary messages of one user."""

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from bot_obormot.fsm.temporary_messages import TemporaryMessages


@pytest.fixture(name="state")
def fixture_state() -> FSMContext:
    """Create the FSM context of one private chat in memory."""
    key = StorageKey(bot_id=7301552, chat_id=428317650, user_id=428317650)
    return FSMContext(storage=MemoryStorage(), key=key)


@pytest.mark.asyncio
async def test_take_returns_the_messages_of_every_handler_that_added_some(
    state: FSMContext,
) -> None:
    await TemporaryMessages(state).add(731)
    await TemporaryMessages(state).add(744, 745)
    expected_ids = [731, 744, 745]
    assert await TemporaryMessages(state).take() == expected_ids, (
        "a later handler overwrote the messages of an earlier one"
    )


@pytest.mark.asyncio
async def test_take_forgets_the_taken_messages(state: FSMContext) -> None:
    messages = TemporaryMessages(state)
    await messages.add(862)
    await messages.take()
    expected_empty: list[int] = []
    assert await messages.take() == expected_empty, "taken messages came back"


@pytest.mark.asyncio
async def test_take_returns_nothing_before_any_message_is_added(
    state: FSMContext,
) -> None:
    expected_empty: list[int] = []
    assert await TemporaryMessages(state).take() == expected_empty, (
        "a fresh user has temporary messages"
    )
