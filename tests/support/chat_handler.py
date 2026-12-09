# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Recording collaborators for chat handler tests."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from aiogram.types import Message


class RecordingAggregator:
    """Return a configured aggregation result and record each call."""

    def __init__(self, calls: list[object]) -> None:
        """Share the call log and start with a non-empty finished result."""
        self.calls = calls
        self.result: str | None = "входящий текст"
        self.delayed = False
        self.texts: list[str | None] = []

    async def register(
        self, _message: Message, _user_id: int, text: str
    ) -> asyncio.Future[str] | None:
        """Record the call and return the configured result as a future."""
        self.calls.append("aggregate")
        self.texts.append(text)
        if self.result is None:
            return None
        future: asyncio.Future[str] = asyncio.get_running_loop().create_future()
        if not self.delayed:
            future.set_result(self.result)
        return future


class RecordingUserLocks:
    """Report a configured number of pending requests and record each hold."""

    def __init__(self, calls: list[object]) -> None:
        """Share the call log and start with no pending requests."""
        self.calls = calls
        self.pending_count = 0
        self.entered = asyncio.Event()

    def pending(self, _user_id: int) -> int:
        """Return the configured number of pending requests."""
        return self.pending_count

    @asynccontextmanager
    async def hold(self, _user_id: int) -> AsyncIterator[None]:
        """Record entering and leaving the lock."""
        self.calls.append("lock-enter")
        self.entered.set()
        try:
            yield
        finally:
            self.calls.append("lock-exit")
