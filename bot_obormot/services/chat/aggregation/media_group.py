# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Collection of the messages of one album."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from operator import attrgetter
from typing import TYPE_CHECKING

from bot_obormot.services.chat.aggregation.config import MEDIA_GROUP_WINDOW

if TYPE_CHECKING:
    from aiogram.types import Message


@dataclass
class _OpenAlbum:
    """Items of an album that still accepts messages."""

    items: list[Message]
    arrived: asyncio.Event = field(default_factory=asyncio.Event)
    future: asyncio.Future[tuple[Message, ...]] = field(
        default_factory=lambda: asyncio.get_running_loop().create_future()
    )


async def _arrives(event: asyncio.Event, window: float) -> bool:
    """Return whether the event is set within the window."""
    try:
        await asyncio.wait_for(event.wait(), timeout=window)
    except TimeoutError:
        return False
    return True


class MediaGroupCollector:
    """Collect the messages of an album, so the album gets one answer.

    Telegram delivers an album as separate messages that share a media group
    identifier. The first message opens the album; the album closes once no
    further item arrives within the window and hands out its items in album
    order. An album is open exactly while it is registered here.
    """

    def __init__(self, window: float = MEDIA_GROUP_WINDOW) -> None:
        """Start without open albums; the window is the quiet time that closes one."""
        self._window = window
        self._albums: dict[tuple[int, str | None], _OpenAlbum] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    def join(self, message: Message) -> asyncio.Future[tuple[Message, ...]] | None:
        """Return the future items of a new album, or None for a later item.

        The future is shielded, so cancelling a waiter does not close the album.
        """
        key = (message.chat.id, message.media_group_id)
        album = self._albums.get(key)
        if album is not None:
            album.items.append(message)
            album.arrived.set()
            return None
        album = _OpenAlbum([message])
        self._albums[key] = album
        task = asyncio.create_task(
            self._quiet(album), name=f"media_group_{message.media_group_id}"
        )
        self._tasks.add(task)
        task.add_done_callback(lambda done: self._close(key, album, done))
        return asyncio.shield(album.future)

    async def _quiet(self, album: _OpenAlbum) -> None:
        """Return once no item of the album arrived within the window."""
        arrived = True
        while arrived:
            album.arrived.clear()
            arrived = await _arrives(album.arrived, self._window)

    def _close(
        self, key: tuple[int, str | None], album: _OpenAlbum, task: asyncio.Task[None]
    ) -> None:
        """Hand out the items in album order, also when the wait was cancelled."""
        self._tasks.discard(task)
        del self._albums[key]
        album.future.set_result(
            tuple(sorted(album.items, key=attrgetter("message_id")))
        )
