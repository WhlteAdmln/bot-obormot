# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Middleware that keeps the tasks of the Telegram updates being handled."""

import asyncio
import logging
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from bot_obormot.middlewares.aliases import MiddlewareData, NextHandler

logger = logging.getLogger(__name__)


class UpdateTaskMiddleware(BaseMiddleware):
    """Tracks running update handlers so shutdown can finish them first."""

    def __init__(self, grace: float) -> None:
        """Start with no running update and the seconds that drain waits for them."""
        self._grace = grace
        self._tasks: set[asyncio.Task[Any]] = set()

    async def __call__(
        self,
        handler: NextHandler,
        event: TelegramObject,
        data: MiddlewareData,
    ) -> object:
        """Run the update handler while its task is tracked."""
        task = asyncio.current_task()
        if task is None:
            return await handler(event, data)
        self._tasks.add(task)
        try:
            return await handler(event, data)
        finally:
            self._tasks.discard(task)

    async def drain(self) -> None:
        """Wait for the running updates up to the grace period and cancel the rest."""
        if not self._tasks:
            return
        _, pending = await asyncio.wait(set(self._tasks), timeout=self._grace)
        if not pending:
            return
        logger.warning(
            "Cancelling %d update handlers still running after %.0f seconds",
            len(pending),
            self._grace,
        )
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
