# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the collection of album messages."""

import asyncio
from types import SimpleNamespace

import pytest

from bot_obormot.services.chat.aggregation.media_group import MediaGroupCollector


def _item(message_id: int, group: str, chat_id: int = 501) -> SimpleNamespace:
    return SimpleNamespace(
        message_id=message_id, chat=SimpleNamespace(id=chat_id), media_group_id=group
    )


@pytest.mark.asyncio
async def test_join_returns_none_for_a_later_item_of_an_open_album() -> None:
    collector = MediaGroupCollector(window=0.05)
    first = collector.join(_item(31, "13994470117"))
    later = collector.join(_item(32, "13994470117"))
    await asyncio.wait_for(first, timeout=1)
    assert later is None, "a later album item opened its own request"


@pytest.mark.asyncio
async def test_join_yields_the_items_in_album_order() -> None:
    collector = MediaGroupCollector(window=0.05)
    items = [_item(908, "альбом-7"), _item(906, "альбом-7"), _item(907, "альбом-7")]
    album = collector.join(items[0])
    for item in items[1:]:
        collector.join(item)
    received = [item.message_id for item in await asyncio.wait_for(album, timeout=1)]
    expected = [906, 907, 908]
    assert received == expected, "the album items are not in album order"


@pytest.mark.asyncio
async def test_join_keeps_an_album_open_while_items_keep_arriving() -> None:
    collector = MediaGroupCollector(window=0.2)
    album = collector.join(_item(4401, "slow-upload"))
    for message_id in (4402, 4403):
        await asyncio.sleep(0.12)
        collector.join(_item(message_id, "slow-upload"))
    received = len(await asyncio.wait_for(album, timeout=2))
    expected = 3
    assert received == expected, "the album closed while its items still arrived"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("first", "second"),
    [(("g-1", 77), ("g-2", 77)), (("same-group", 77), ("same-group", -1009))],
    ids=["other-group", "other-chat"],
)
async def test_join_keeps_different_albums_apart(
    first: tuple[str, int], second: tuple[str, int]
) -> None:
    collector = MediaGroupCollector(window=0.05)
    collector.join(_item(5, first[0], first[1]))
    other = collector.join(_item(6, second[0], second[1]))
    received = [item.message_id for item in await asyncio.wait_for(other, timeout=1)]
    expected = [6]
    assert received == expected, "two different albums were mixed"


@pytest.mark.asyncio
async def test_join_opens_a_new_album_after_the_previous_one_closed() -> None:
    collector = MediaGroupCollector(window=0.03)
    await asyncio.wait_for(collector.join(_item(70, "повтор")), timeout=1)
    again = collector.join(_item(71, "повтор"))
    received = [item.message_id for item in await asyncio.wait_for(again, timeout=1)]
    expected = [71]
    assert received == expected, "a closed album accepted a new item"


@pytest.mark.asyncio
async def test_join_hands_out_the_items_when_the_collection_is_cancelled() -> None:
    collector = MediaGroupCollector(window=30)
    album = collector.join(_item(12, "shutdown"))
    collector.join(_item(13, "shutdown"))
    name = "media_group_shutdown"
    for task in asyncio.all_tasks():
        if task.get_name() == name:
            task.cancel()
    received = len(await asyncio.wait_for(album, timeout=1))
    expected = 2
    assert received == expected, "a cancelled collection left its waiter hanging"
