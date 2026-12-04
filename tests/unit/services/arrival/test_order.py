# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the arrival order of the messages of each user."""

import asyncio

import pytest

from bot_obormot.services.arrival import ArrivalOrder


@pytest.mark.asyncio
async def test_keeps_a_later_turn_waiting_while_an_earlier_one_is_held() -> None:
    order = ArrivalOrder(5.0)
    earlier = order.enter(4417)
    later = asyncio.create_task(order.enter(4417).wait())
    done, _ = await asyncio.wait({later}, timeout=0.05)
    earlier.release()
    await later
    expected_done: set[asyncio.Task[None]] = set()
    assert done == expected_done, "a later turn went ahead of a held one"


@pytest.mark.asyncio
async def test_lets_a_later_turn_go_once_the_earlier_one_is_released() -> None:
    order = ArrivalOrder(5.0)
    earlier = order.enter(902)
    later = asyncio.create_task(order.enter(902).wait())
    earlier.release()
    done, _ = await asyncio.wait({later}, timeout=1)
    assert later in done, "a later turn kept waiting after the release"


@pytest.mark.asyncio
async def test_lets_the_turn_of_another_user_go_at_once() -> None:
    order = ArrivalOrder(5.0)
    held = order.enter(3301)
    other = asyncio.create_task(order.enter(7788).wait())
    done, _ = await asyncio.wait({other}, timeout=1)
    held.release()
    assert other in done, "another user waited for a held turn"


@pytest.mark.asyncio
async def test_keeps_a_turn_waiting_for_a_held_turn_behind_a_released_one() -> None:
    order = ArrivalOrder(5.0)
    first = order.enter(615)
    order.enter(615).release()
    third = asyncio.create_task(order.enter(615).wait())
    done, _ = await asyncio.wait({third}, timeout=0.05)
    first.release()
    await third
    expected_done: set[asyncio.Task[None]] = set()
    assert done == expected_done, "a turn skipped a held earlier turn"


@pytest.mark.asyncio
async def test_lets_a_new_turn_go_after_every_earlier_turn_is_released() -> None:
    order = ArrivalOrder(5.0)
    order.enter(2024).release()
    order.enter(2024).release()
    fresh = asyncio.create_task(order.enter(2024).wait())
    done, _ = await asyncio.wait({fresh}, timeout=1)
    assert fresh in done, "a new turn waited for released turns"
