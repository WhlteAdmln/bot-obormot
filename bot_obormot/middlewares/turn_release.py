# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Middleware that frees the arrival turns that no handler keeps."""

from aiogram import BaseMiddleware
from aiogram.dispatcher.flags import get_flag
from aiogram.types import TelegramObject

from bot_obormot.middlewares.aliases import MiddlewareData, NextHandler
from bot_obormot.services.arrival import ORDER_FLAG


class TurnReleaseMiddleware(BaseMiddleware):
    """Releases the arrival turn once the chosen handler does not keep the order.

    Commands and dialogs then never hold back the later messages of a user;
    only a handler with the order flag releases its turn itself.
    """

    async def __call__(
        self,
        handler: NextHandler,
        event: TelegramObject,
        data: MiddlewareData,
    ) -> object:
        """Release the turn of an unordered handler and pass the event on."""
        turn = data.get("arrival")
        if turn is not None and not get_flag(data, ORDER_FLAG):
            turn.release()
        return await handler(event, data)
