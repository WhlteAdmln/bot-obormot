# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Bot notices that the next message of the user deletes."""

from typing import TYPE_CHECKING

from bot_obormot.fsm.keys import TEMPORARY_MESSAGES_KEY

if TYPE_CHECKING:
    from aiogram.fsm.context import FSMContext


class TemporaryMessages:
    """Temporary messages of one user, kept in the FSM data until the next message.

    Handlers add the IDs of their notices, and the cleanup middleware takes them
    all before the next handler runs. Commands of one user run at the same time,
    so the IDs form a list that every handler extends instead of a slot that the
    last handler overwrites. Each method reads and writes the FSM data without
    yielding in between only with a storage that does not wait for I/O, such as
    the in-memory storage of aiogram; another storage needs its own locking here.
    """

    def __init__(self, state: "FSMContext") -> None:
        """Bind the messages to the FSM context of the user."""
        self._state = state

    async def add(self, *ids: int) -> None:
        """Keep the messages for deletion by the next message of the user."""
        data = await self._state.get_data()
        await self._state.update_data(
            {TEMPORARY_MESSAGES_KEY: [*data.get(TEMPORARY_MESSAGES_KEY, []), *ids]}
        )

    async def take(self) -> list[int]:
        """Return the kept messages and forget them."""
        data = await self._state.get_data()
        await self._state.update_data({TEMPORARY_MESSAGES_KEY: []})
        return list(data.get(TEMPORARY_MESSAGES_KEY, []))
