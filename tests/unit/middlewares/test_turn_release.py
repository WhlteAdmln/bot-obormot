# Copyright (c) 2026 Nikolai Zelensky
# SPDX-License-Identifier: MIT

"""Tests for the middleware that frees the arrival turns no handler keeps."""

import asyncio

import pytest
from aiogram.dispatcher.event.handler import HandlerObject

from bot_obormot.middlewares.turn_release import TurnReleaseMiddleware
from bot_obormot.services.arrival import ORDER_FLAG, ArrivalOrder
from tests.support.middleware_handler import RecordingHandler


async def _callback() -> None:
    return None


@pytest.mark.asyncio
async def test_releases_the_turn_of_a_handler_without_the_order_flag() -> None:
    order = ArrivalOrder(5.0)
    data: dict[str, object] = {
        "arrival": order.enter(1337),
        "handler": HandlerObject(callback=_callback),
    }
    await TurnReleaseMiddleware()(RecordingHandler(), "/history", data)
    later = asyncio.create_task(order.enter(1337).wait())
    done, _ = await asyncio.wait({later}, timeout=1)
    assert later in done, "a command kept the turn of its message"


@pytest.mark.asyncio
async def test_keeps_the_turn_of_a_handler_with_the_order_flag() -> None:
    order = ArrivalOrder(5.0)
    turn = order.enter(2718)
    data: dict[str, object] = {
        "arrival": turn,
        "handler": HandlerObject(callback=_callback, flags={ORDER_FLAG: True}),
    }
    await TurnReleaseMiddleware()(RecordingHandler(), "длинный текст", data)
    later = asyncio.create_task(order.enter(2718).wait())
    done, _ = await asyncio.wait({later}, timeout=0.05)
    turn.release()
    await later
    expected_done: set[asyncio.Task[None]] = set()
    assert done == expected_done, "the chat handler lost the turn of its message"
