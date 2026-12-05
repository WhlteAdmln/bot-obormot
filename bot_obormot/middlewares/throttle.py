# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Limit the rate of incoming events from each user."""

import time
from collections import OrderedDict
from collections.abc import Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from bot_obormot.middlewares.aliases import MiddlewareData, NextHandler


class ThrottleMiddleware(BaseMiddleware):
    """Drop messages when a user sends them too frequently.

    The items of an album count as one event, so an album that passes the
    limit reaches the handler whole.
    """

    def __init__(
        self,
        max_events: int = 10,
        window_seconds: float = 10.0,
        max_tracked_users: int = 5000,
        clock: Callable[[], float] | None = None,
    ) -> None:
        """Validates the limits and prepares the per-user event table."""
        if max_events <= 0:
            msg = "max_events must be positive"
            raise ValueError(msg)
        if window_seconds <= 0:
            msg = "window_seconds must be positive"
            raise ValueError(msg)
        if max_tracked_users <= 0:
            msg = "max_tracked_users must be positive"
            raise ValueError(msg)

        self.max_events = max_events
        self.window = window_seconds
        self.max_tracked_users = max_tracked_users
        self._clock = clock or time.monotonic
        # OrderedDict bounds memory and evicts inactive users when new
        # identifiers appear.
        self._events: OrderedDict[int, list[tuple[float, str | None]]] = OrderedDict()

    async def __call__(
        self,
        handler: NextHandler,
        event: TelegramObject,
        data: MiddlewareData,
    ) -> object:
        """Passes the event on unless the sender exceeded the rate limit."""
        user = data.get("event_from_user")

        if user is None:
            return None

        now = self._clock()
        group = event.media_group_id if isinstance(event, Message) else None
        recent = [
            entry
            for entry in self._events.pop(user.id, [])
            if now - entry[0] < self.window
        ]
        counted = group is not None and any(entry[1] == group for entry in recent)

        if not counted and len(recent) >= self.max_events:
            self._remember(user.id, recent)
            return None

        if not counted:
            recent.append((now, group))
        self._remember(user.id, recent)

        return await handler(event, data)

    def _remember(self, user_id: int, entries: list[tuple[float, str | None]]) -> None:
        self._events[user_id] = entries

        while len(self._events) > self.max_tracked_users:
            self._events.popitem(last=False)
