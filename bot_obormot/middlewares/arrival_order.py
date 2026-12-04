# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Middleware that records the arrival order of messages."""

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from bot_obormot.middlewares.aliases import MiddlewareData, NextHandler
from bot_obormot.services.arrival import ArrivalOrder


class ArrivalOrderMiddleware(BaseMiddleware):
    """Gives each message a turn in the arrival order of its user.

    It runs as an outer middleware, before the filters and the database
    access can let a later message of the user overtake an earlier one, and
    releases the turn once the message is handled.
    """

    def __init__(self, order: ArrivalOrder) -> None:
        """Keep the order that hands out the turns."""
        self._order = order

    async def __call__(
        self,
        handler: NextHandler,
        event: TelegramObject,
        data: MiddlewareData,
    ) -> object:
        """Pass the event on with its turn in the ``arrival`` handler data."""
        user = data.get("event_from_user")
        if user is None:
            return await handler(event, data)
        turn = self._order.enter(user.id)
        data["arrival"] = turn
        try:
            return await handler(event, data)
        finally:
            turn.release()
